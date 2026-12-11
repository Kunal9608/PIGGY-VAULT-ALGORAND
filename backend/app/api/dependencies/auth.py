"""FastAPI authentication, RBAC, CSRF, and step-up dependencies."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from fastapi import Cookie, Depends, Header, Request
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.config import settings
from backend.app.core.constants import UserRole
from backend.app.core.encryption import verify_csrf_token
from backend.app.core.exceptions import AuthenticationError, ForbiddenError
from backend.app.database.session import get_db
from backend.app.models.auth import AuthSession, User
from backend.app.services.auth.service import validate_active_session


@dataclass
class AuthContext:
    session: AuthSession
    user: User
    roles: list[str]

    @property
    def is_admin(self) -> bool:
        return UserRole.ADMIN.value in self.roles


async def _resolve_auth(
    request: Request,
    db: AsyncSession,
    meaningful_activity: bool,
    session_cookie: str | None,
) -> AuthContext:
    token = session_cookie or request.cookies.get(settings.SESSION_COOKIE_NAME) or ""
    sess, user, roles = await validate_active_session(
        db,
        raw_token=token,
        is_meaningful_activity=meaningful_activity,
    )
    # Read endpoints run as a NOLOGIN, non-owner role with tenant-specific policies.
    # Privileged authentication, wallet linking and financial writes keep their explicit
    # service-layer authorization until the write-role rollout is separately tested.
    protected_prefixes = ("/users/", "/wallets", "/vaults", "/transactions", "/ledger/", "/notifications", "/events/sync")
    if (request.method == "GET" and UserRole.ADMIN.value not in roles
            and db.get_bind().dialect.name == "postgresql"
            and any(request.url.path.startswith(settings.API_PREFIX + prefix) for prefix in protected_prefixes)):
        await db.execute(text("SELECT set_config('piggy.user_id', :uid, true)"), {"uid": str(user.id)})
        await db.execute(text("SET LOCAL ROLE piggy_vault_reader"))
    return AuthContext(session=sess, user=user, roles=roles)


async def get_current_auth(
    request: Request,
    db: AsyncSession = Depends(get_db),
    session_cookie: str | None = Cookie(default=None, alias=settings.SESSION_COOKIE_NAME),
) -> AuthContext:
    return await _resolve_auth(request, db, meaningful_activity=True, session_cookie=session_cookie)


async def get_current_auth_passive(
    request: Request,
    db: AsyncSession = Depends(get_db),
    session_cookie: str | None = Cookie(default=None, alias=settings.SESSION_COOKIE_NAME),
) -> AuthContext:
    """Used by SSE/heartbeat/background status checks; never extends 5-day idle expiration."""
    return await _resolve_auth(request, db, meaningful_activity=False, session_cookie=session_cookie)


async def require_csrf(
    request: Request,
    auth: AuthContext = Depends(get_current_auth),
    x_csrf_token: str | None = Header(default=None, alias="X-CSRF-Token"),
) -> AuthContext:
    if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        if not x_csrf_token or not verify_csrf_token(x_csrf_token, str(auth.session.id)):
            raise ForbiddenError("Invalid or missing CSRF token.", code="CSRF_INVALID")
    return auth


async def require_admin(auth: AuthContext = Depends(require_csrf)) -> AuthContext:
    if not auth.is_admin:
        raise ForbiddenError("Administrator privileges required.", code="ADMIN_REQUIRED")
    return auth


async def require_step_up(auth: AuthContext = Depends(require_csrf)) -> AuthContext:
    now = datetime.now(timezone.utc)
    verified_at = auth.session.step_up_verified_at
    if verified_at is None or (now - verified_at).total_seconds() > settings.STEP_UP_AUTH_VALIDITY_SECONDS:
        raise AuthenticationError(
            "Fresh OTP verification required for this sensitive operation.",
            code="STEP_UP_REQUIRED",
        )
    return auth
