"""Passwordless OTP authentication, registration, session management, and step-up endpoints."""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Cookie, Depends, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.api.dependencies.auth import AuthContext, get_current_auth, get_current_auth_passive
from backend.app.core.config import settings
from backend.app.core.constants import OtpPurpose
from backend.app.core.encryption import decrypt_field, generate_csrf_token
from backend.app.core.exceptions import RateLimitError
from backend.app.database.session import get_db
from backend.app.integrations.redis.client import redis_manager
from backend.app.schemas.v1 import OtpRequestPayload, OtpVerifyPayload, RegisterRequest
from backend.app.services.auth.service import (
    record_audit_log,
    register_investor,
    request_otp,
    validate_active_session,
    verify_otp_and_login,
)

router = APIRouter(prefix="/auth", tags=["auth"])


def _set_session_cookie(response: Response, raw_token: str) -> None:
    response.set_cookie(
        key=settings.SESSION_COOKIE_NAME,
        value=raw_token,
        httponly=settings.SESSION_COOKIE_HTTPONLY,
        secure=settings.SESSION_COOKIE_SECURE and settings.is_production,
        samesite=settings.SESSION_COOKIE_SAMESITE,
        max_age=settings.SESSION_ABSOLUTE_TIMEOUT_DAYS * 86400,
        path="/",
    )


@router.post("/register", status_code=202)
async def register(payload: RegisterRequest, request: Request, db: AsyncSession = Depends(get_db)) -> dict:
    ip = request.client.host if request.client else "unknown"
    allowed, retry = await redis_manager.check_rate_limit(f"otp-request:{ip}", settings.OTP_IP_LIMIT_PER_HOUR, 3600)
    if not allowed:
        raise RateLimitError("Too many verification requests.", retry_after=retry)
    return await register_investor(
        db,
        full_name=payload.full_name,
        username=payload.username,
        email=str(payload.email),
        terms_accepted=payload.terms_accepted,
        privacy_accepted=payload.privacy_accepted,
        ip_addr=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )


@router.post("/otp/request", status_code=202)
async def send_otp(payload: OtpRequestPayload, request: Request, db: AsyncSession = Depends(get_db)) -> dict:
    ip = request.client.host if request.client else "unknown"
    allowed, retry = await redis_manager.check_rate_limit(f"otp-request:{ip}", settings.OTP_IP_LIMIT_PER_HOUR, 3600)
    if not allowed:
        raise RateLimitError("Too many verification requests.", retry_after=retry)
    return await request_otp(
        db,
        identifier=payload.identifier,
        purpose=OtpPurpose(payload.purpose),
        ip_addr=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )


@router.post("/otp/verify")
async def verify_otp(
    payload: OtpVerifyPayload,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> dict:
    raw_token, csrf_token, user, roles = await verify_otp_and_login(
        db,
        identifier=payload.identifier,
        challenge_id=payload.challenge_id,
        otp_code=payload.otp_code,
        purpose=OtpPurpose(payload.purpose),
        ip_addr=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
    )
    _set_session_cookie(response, raw_token)
    dashboard_route = "/admin/overview" if "admin" in roles else "/investor/overview"
    return {
        "authenticated": True,
        "csrf_token": csrf_token,
        "redirect_to": dashboard_route,
        "user": {
            "id": str(user.id),
            "username": user.username,
            "full_name": decrypt_field(user.full_name_encrypted, aad=str(user.id)),
            "email": decrypt_field(user.email_encrypted, aad=str(user.id)),
            "roles": roles,
        },
    }


@router.post("/logout")
async def logout(
    request: Request,
    response: Response,
    auth: AuthContext = Depends(get_current_auth_passive),
    db: AsyncSession = Depends(get_db),
) -> dict:
    auth.session.revoked_at = datetime.now(timezone.utc)
    auth.session.revocation_reason = "user_logout"
    await db.flush()
    await record_audit_log(
        db,
        actor_user_id=auth.user.id,
        action="auth.logout",
        resource_type="auth_session",
        resource_id=str(auth.session.id),
        ip_addr=request.client.host if request.client else None,
    )
    response.delete_cookie(key=settings.SESSION_COOKIE_NAME, path="/")
    return {"logged_out": True}


@router.get("/session")
async def get_session_probe(
    db: AsyncSession = Depends(get_db),
    session_cookie: str | None = Cookie(default=None, alias=settings.SESSION_COOKIE_NAME),
) -> dict:
    """Bootstrap session probe returning 200 authenticated=false cleanly for unauthenticated visitors."""
    if not session_cookie:
        return {"authenticated": False}
    try:
        sess, user, roles = await validate_active_session(
            db, raw_token=session_cookie, is_meaningful_activity=False
        )
    except Exception:
        return {"authenticated": False}
    return {
        "authenticated": True,
        "csrf_token": generate_csrf_token(str(sess.id)),
        "user": {
            "id": str(user.id),
            "username": user.username,
            "full_name": decrypt_field(user.full_name_encrypted, aad=str(user.id)),
            "email": decrypt_field(user.email_encrypted, aad=str(user.id)),
            "roles": roles,
            "status": user.status,
        },
    }


@router.get("/me")
async def get_me(auth: AuthContext = Depends(get_current_auth)) -> dict:
    return {
        "authenticated": True,
        "csrf_token": generate_csrf_token(str(auth.session.id)),
        "session": {
            "id": str(auth.session.id),
            "device_label": auth.session.device_label,
            "last_activity_at": auth.session.last_activity_at.isoformat(),
            "idle_expires_at": auth.session.idle_expires_at.isoformat(),
            "absolute_expires_at": auth.session.absolute_expires_at.isoformat(),
        },
        "user": {
            "id": str(auth.user.id),
            "username": auth.user.username,
            "full_name": decrypt_field(auth.user.full_name_encrypted, aad=str(auth.user.id)),
            "email": decrypt_field(auth.user.email_encrypted, aad=str(auth.user.id)),
            "roles": auth.roles,
            "status": auth.user.status,
        },
    }
