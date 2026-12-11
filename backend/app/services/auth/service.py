"""Passwordless OTP authentication, single-device session management, and audit logging."""
from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.config import settings
from backend.app.core.constants import AccountStatus, EmailPriority, OtpPurpose, UserRole
from backend.app.core.encryption import (
    compute_audit_hmac,
    compute_blind_index,
    compute_otp_digest,
    compute_session_digest,
    decrypt_field,
    encrypt_field,
    generate_csrf_token,
    generate_session_token,
    verify_otp_digest,
)
from backend.app.core.exceptions import (
    AuthenticationError,
    ConflictError,
    ForbiddenError,
    RateLimitError,
    ValidationError,
)
from backend.app.core.security import (
    generate_alphanumeric_otp,
    is_valid_otp_format,
    normalize_identifier,
    normalize_otp_input,
)
from backend.app.events.bus import event_bus
from backend.app.models.auth import (
    AuthChallenge,
    AuthSession,
    LoginAttempt,
    Role,
    User,
    UserRoleAssignment,
    UserSettings,
)
from backend.app.models.comms_audit import AuditLog, SecurityEvent
from backend.app.services.email.outbox import enqueue_email
from backend.app.services.notifications.service import create_notification


def _as_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def hash_ip(ip_addr: Optional[str]) -> Optional[str]:
    if not ip_addr:
        return None
    return hashlib.sha256(f"ip:{ip_addr}:{settings.BLIND_INDEX_KEY}".encode("utf-8")).hexdigest()


async def record_audit_log(
    db: AsyncSession,
    *,
    actor_user_id: Optional[uuid.UUID],
    action: str,
    resource_type: str,
    resource_id: Optional[str] = None,
    ip_addr: Optional[str] = None,
    correlation_id: Optional[str] = None,
    details: Optional[dict] = None,
) -> AuditLog:
    ip_h = hash_ip(ip_addr)
    canonical = json.dumps(
        {
            "actor": str(actor_user_id) if actor_user_id else None,
            "action": action,
            "resource_type": resource_type,
            "resource_id": resource_id,
            "details": details or {},
        },
        sort_keys=True,
        default=str,
    )
    entry = AuditLog(
        actor_user_id=actor_user_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        ip_hash=ip_h,
        correlation_id=correlation_id,
        details_json=details or {},
        integrity_hmac=compute_audit_hmac(canonical),
    )
    db.add(entry)
    await db.flush()
    return entry


async def get_user_roles(db: AsyncSession, user_id: uuid.UUID) -> list[str]:
    stmt = (
        select(Role.name)
        .join(UserRoleAssignment, UserRoleAssignment.role_id == Role.id)
        .where(UserRoleAssignment.user_id == user_id)
    )
    return list((await db.execute(stmt)).scalars().all())


async def register_investor(
    db: AsyncSession,
    *,
    full_name: str,
    username: str,
    email: str,
    terms_accepted: bool,
    privacy_accepted: bool,
    ip_addr: Optional[str] = None,
    user_agent: Optional[str] = None,
) -> dict:
    if not terms_accepted or not privacy_accepted:
        raise ValidationError("You must accept the Terms of Service and Privacy Policy.")

    kind_u, norm_username = normalize_identifier(username)
    if kind_u != "username":
        raise ValidationError("Username must be 3-32 alphanumeric characters.")
    kind_e, norm_email = normalize_identifier(email)
    if kind_e != "email":
        raise ValidationError("Valid email address is required.")

    email_bidx = compute_blind_index(norm_email, namespace="email")

    existing = (
        await db.execute(
            select(User).where(
                (User.username_normalized == norm_username) | (User.email_blind_index == email_bidx)
            )
        )
    ).scalars().first()
    if existing is not None:
        if (existing.status != AccountStatus.PENDING_VERIFICATION.value
                or existing.email_blind_index != email_bidx
                or existing.username_normalized != norm_username):
            raise ConflictError("An account with this username or email already exists.")
        user = existing
        user.full_name_encrypted = encrypt_field(full_name.strip(), aad=str(user.id)) or ""
    else:
        user_id = uuid.uuid4()
        now = datetime.now(timezone.utc)
        user = User(
            id=user_id,
            username=username.strip(),
            username_normalized=norm_username,
            email_encrypted=encrypt_field(norm_email, aad=str(user_id)) or "",
            email_blind_index=email_bidx,
            full_name_encrypted=encrypt_field(full_name.strip(), aad=str(user_id)) or "",
            status=AccountStatus.PENDING_VERIFICATION.value,
            terms_accepted_at=now,
            privacy_accepted_at=now,
        )
        db.add(user)
        await db.flush()

        role = (await db.execute(select(Role).where(Role.name == UserRole.INVESTOR.value))).scalar_one_or_none()
        if role is None:
            role = Role(name=UserRole.INVESTOR.value, description="Standard non-custodial vault investor")
            db.add(role)
            await db.flush()
        db.add(UserRoleAssignment(user_id=user.id, role_id=role.id))
        db.add(UserSettings(user_id=user.id))
        await db.flush()

    challenge = await _issue_otp_challenge(
        db,
        user=user,
        email_plain=norm_email,
        purpose=OtpPurpose.REGISTER,
        template_name="registration_otp",
        subject="Verify your PIGGY VAULT account",
        ip_addr=ip_addr,
        user_agent=user_agent,
    )
    await record_audit_log(
        db,
        actor_user_id=user.id,
        action="auth.register_requested",
        resource_type="user",
        resource_id=str(user.id),
        ip_addr=ip_addr,
    )
    return {
        "challenge_id": str(challenge.id),
        "expires_in_seconds": settings.OTP_EXPIRY_SECONDS,
        "resend_cooldown_seconds": settings.OTP_RESEND_COOLDOWN_SECONDS,
        "message": "Verification code requested. Check your email shortly.",
    }


async def request_otp(
    db: AsyncSession,
    *,
    identifier: str,
    purpose: OtpPurpose = OtpPurpose.LOGIN,
    ip_addr: Optional[str] = None,
    user_agent: Optional[str] = None,
) -> dict:
    try:
        kind, norm_val = normalize_identifier(identifier)
    except ValueError:
        return {
            "accepted": True,
            "expires_in_seconds": settings.OTP_EXPIRY_SECONDS,
            "resend_cooldown_seconds": settings.OTP_RESEND_COOLDOWN_SECONDS,
            "message": "If an eligible account matches that identifier, an 8-character OTP has been sent.",
        }

    bidx = compute_blind_index(norm_val, namespace="email") if kind == "email" else None
    if kind == "email":
        user = (await db.execute(select(User).where(User.email_blind_index == bidx))).scalar_one_or_none()
    else:
        user = (await db.execute(select(User).where(User.username_normalized == norm_val))).scalar_one_or_none()

    if user is None or user.status == AccountStatus.SUSPENDED.value:
        # Prevent account enumeration with uniform response
        return {
            "accepted": True,
            "expires_in_seconds": settings.OTP_EXPIRY_SECONDS,
            "resend_cooldown_seconds": settings.OTP_RESEND_COOLDOWN_SECONDS,
            "message": "If an eligible account matches that identifier, an 8-character OTP has been sent.",
        }

    email_plain = decrypt_field(user.email_encrypted, aad=str(user.id)) or ""
    template = "login_otp" if purpose == OtpPurpose.LOGIN else "registration_otp"
    subject = "Your PIGGY VAULT sign-in code" if purpose == OtpPurpose.LOGIN else "Your PIGGY VAULT verification code"
    challenge = await _issue_otp_challenge(
        db,
        user=user,
        email_plain=email_plain,
        purpose=purpose,
        template_name=template,
        subject=subject,
        ip_addr=ip_addr,
        user_agent=user_agent,
    )
    return {
        "accepted": True,
        "challenge_id": str(challenge.id),
        "expires_in_seconds": settings.OTP_EXPIRY_SECONDS,
        "resend_cooldown_seconds": settings.OTP_RESEND_COOLDOWN_SECONDS,
        "message": "If an eligible account matches that identifier, an 8-character OTP has been sent.",
    }


async def _issue_otp_challenge(
    db: AsyncSession,
    *,
    user: User,
    email_plain: str,
    purpose: OtpPurpose,
    template_name: str,
    subject: str,
    ip_addr: Optional[str],
    user_agent: Optional[str],
) -> AuthChallenge:
    now = datetime.now(timezone.utc)

    # Serialize issuance and verification using a consistent user-before-challenge lock order.
    await db.execute(select(User.id).where(User.id == user.id).with_for_update())
    count = await db.scalar(select(func.count()).select_from(AuthChallenge).where(
        AuthChallenge.user_id == user.id, AuthChallenge.created_at >= now - timedelta(hours=1)
    ))
    if count >= settings.OTP_REQUEST_LIMIT_PER_HOUR:
        raise RateLimitError("Too many verification requests.", retry_after=3600)

    # Check active resend cooldown
    active_stmt = (
        select(AuthChallenge)
        .where(
            AuthChallenge.user_id == user.id,
            AuthChallenge.purpose == purpose.value,
            AuthChallenge.consumed_at.is_(None),
            AuthChallenge.invalidated_at.is_(None),
            AuthChallenge.expires_at > now,
        )
        .order_by(AuthChallenge.created_at.desc())
        .limit(1)
    )
    prev = (await db.execute(active_stmt)).scalar_one_or_none()
    if prev and _as_utc(prev.resend_available_at) > now:
        wait_sec = int((_as_utc(prev.resend_available_at) - now).total_seconds()) + 1
        raise RateLimitError("Please wait before requesting a new code.", retry_after=wait_sec)

    # Invalidate all prior unconsumed challenges for this user & purpose
    await db.execute(
        update(AuthChallenge)
        .where(
            AuthChallenge.user_id == user.id,
            AuthChallenge.purpose == purpose.value,
            AuthChallenge.consumed_at.is_(None),
            AuthChallenge.invalidated_at.is_(None),
        )
        .values(invalidated_at=now)
    )

    challenge_id = uuid.uuid4()
    otp_code = generate_alphanumeric_otp(settings.OTP_LENGTH)
    expires_at = now + timedelta(seconds=settings.OTP_EXPIRY_SECONDS)
    resend_at = now + timedelta(seconds=settings.OTP_RESEND_COOLDOWN_SECONDS)

    challenge = AuthChallenge(
        id=challenge_id,
        user_id=user.id,
        purpose=purpose.value,
        otp_digest=compute_otp_digest(str(challenge_id), otp_code, purpose.value),
        attempts=0,
        max_attempts=settings.OTP_MAX_ATTEMPTS,
        expires_at=expires_at,
        resend_available_at=resend_at,
        request_ip_hash=hash_ip(ip_addr),
        user_agent=(user_agent or "")[:512] or None,
    )
    db.add(challenge)
    await db.flush()

    await enqueue_email(
        db,
        user_id=user.id,
        recipient_email=email_plain,
        template_name=template_name,
        subject=subject,
        priority=EmailPriority.CRITICAL_OTP,
        context={"username": user.username},
        dedup_key=f"otp:{challenge_id}",
        expires_at=expires_at,
        otp_plaintext=otp_code,
    )
    # Commit challenge and durable outbox together; delivery is worker-owned.
    return challenge


async def verify_otp_and_login(
    db: AsyncSession,
    *,
    identifier: Optional[str],
    challenge_id: Optional[str],
    otp_code: str,
    purpose: OtpPurpose = OtpPurpose.LOGIN,
    ip_addr: Optional[str] = None,
    user_agent: Optional[str] = None,
) -> tuple[str, str, User, list[str]]:
    normalized_otp = normalize_otp_input(otp_code)

    now = datetime.now(timezone.utc)
    user: Optional[User] = None

    if challenge_id:
        try:
            cid = uuid.UUID(challenge_id)
        except ValueError as exc:
            raise AuthenticationError("Invalid verification challenge.", code="INVALID_CHALLENGE") from exc
        owner_id = await db.scalar(select(AuthChallenge.user_id).where(AuthChallenge.id == cid))
        if owner_id is None:
            raise AuthenticationError("Invalid or expired verification code.", code="INVALID_OTP")
        user = (await db.execute(select(User).where(User.id == owner_id).with_for_update())).scalar_one_or_none()
        challenge = (await db.execute(select(AuthChallenge).where(AuthChallenge.id == cid).with_for_update())).scalar_one_or_none()
    elif identifier:
        kind, norm_val = normalize_identifier(identifier)
        if kind == "email":
            bidx = compute_blind_index(norm_val, namespace="email")
            user = (await db.execute(select(User).where(User.email_blind_index == bidx).with_for_update())).scalar_one_or_none()
        else:
            user = (await db.execute(select(User).where(User.username_normalized == norm_val).with_for_update())).scalar_one_or_none()
        if user is None:
            raise AuthenticationError("Invalid or expired verification code.", code="INVALID_OTP")
        ch_stmt = (
            select(AuthChallenge)
            .where(
                AuthChallenge.user_id == user.id,
                AuthChallenge.purpose == purpose.value,
                AuthChallenge.consumed_at.is_(None),
                AuthChallenge.invalidated_at.is_(None),
            )
            .order_by(AuthChallenge.created_at.desc())
            .limit(1)
            .with_for_update()
        )
        challenge = (await db.execute(ch_stmt)).scalar_one_or_none()
    else:
        raise ValidationError("Identifier or challenge_id is required.")

    if user is None or challenge is None:
        raise AuthenticationError("Invalid or expired verification code.", code="INVALID_OTP")
    if user.status == AccountStatus.SUSPENDED.value:
        raise ForbiddenError("Account is suspended.", code="ACCOUNT_SUSPENDED")
    if identifier:
        try:
            kind, normalized = normalize_identifier(identifier)
        except ValueError as exc:
            raise AuthenticationError("Invalid verification code.", code="INVALID_OTP") from exc
        matches = (user.email_blind_index == compute_blind_index(normalized, namespace="email")
                   if kind == "email" else user.username_normalized == normalized)
        if not matches:
            raise AuthenticationError("Invalid verification code.", code="INVALID_OTP")
    if challenge.purpose != purpose.value or purpose not in {OtpPurpose.LOGIN, OtpPurpose.REGISTER}:
        raise AuthenticationError("Invalid verification code.", code="INVALID_OTP")
    if challenge.consumed_at is not None or challenge.invalidated_at is not None:
        raise AuthenticationError("Verification code has already been used or invalidated.", code="OTP_REPLAYED")
    if now > _as_utc(challenge.expires_at):
        raise AuthenticationError("Verification code has expired. Request a new one.", code="OTP_EXPIRED")
    if challenge.attempts >= challenge.max_attempts:
        raise AuthenticationError("Maximum verification attempts exceeded. Request a new code.", code="OTP_LOCKED")

    ip_h = hash_ip(ip_addr)
    if not is_valid_otp_format(normalized_otp) or not verify_otp_digest(str(challenge.id), normalized_otp, challenge.purpose, challenge.otp_digest):
        challenge.attempts += 1
        db.add(
            LoginAttempt(
                identifier_blind_index=user.email_blind_index,
                user_id=user.id,
                ip_hash=ip_h,
                outcome="invalid_otp",
                user_agent=(user_agent or "")[:512] or None,
            )
        )
        if challenge.attempts >= challenge.max_attempts:
            challenge.invalidated_at = now
            db.add(
                SecurityEvent(
                    user_id=user.id,
                    event_type="otp_max_attempts_exceeded",
                    severity="high",
                    ip_hash=ip_h,
                    description="Maximum OTP verification attempts reached; challenge locked.",
                )
            )
            email_plain = decrypt_field(user.email_encrypted, aad=str(user.id)) or ""
            await enqueue_email(
                db,
                user_id=user.id,
                recipient_email=email_plain,
                template_name="suspicious_login_warning",
                subject="Security Alert: Failed Sign-In Attempts",
                priority=EmailPriority.SECURITY,
                context={"username": user.username},
            )
        # Persist the rejected attempt and any lockout before returning 401.
        await db.commit()
        raise AuthenticationError("Invalid verification code.", code="INVALID_OTP")

    # Atomic consumption
    challenge.consumed_at = now
    was_pending = user.status == AccountStatus.PENDING_VERIFICATION.value
    if was_pending:
        user.status = AccountStatus.ACTIVE.value
        user.email_verified_at = now
    user.last_login_at = now

    # Single-device session enforcement: lock and revoke any existing active session
    active_sessions = (
        await db.execute(
            select(AuthSession)
            .where(AuthSession.user_id == user.id, AuthSession.revoked_at.is_(None))
            .with_for_update()
        )
    ).scalars().all()
    had_prior_session = len(active_sessions) > 0
    for old_sess in active_sessions:
        old_sess.revoked_at = now
        old_sess.revocation_reason = "new_device_login"
    await db.flush()

    raw_token = generate_session_token()
    session_id = uuid.uuid4()
    new_session = AuthSession(
        id=session_id,
        user_id=user.id,
        token_digest=compute_session_digest(raw_token),
        last_activity_at=now,
        idle_expires_at=now + timedelta(seconds=settings.SESSION_IDLE_TIMEOUT_SECONDS),
        absolute_expires_at=now + timedelta(days=settings.SESSION_ABSOLUTE_TIMEOUT_DAYS),
        step_up_verified_at=now,
        device_label=_derive_device_label(user_agent),
        ip_hash=ip_h,
        user_agent=(user_agent or "")[:512] or None,
    )
    db.add(new_session)
    db.add(
        LoginAttempt(
            identifier_blind_index=user.email_blind_index,
            user_id=user.id,
            ip_hash=ip_h,
            outcome="success",
            user_agent=(user_agent or "")[:512] or None,
        )
    )
    await db.flush()

    email_plain = decrypt_field(user.email_encrypted, aad=str(user.id)) or ""
    if was_pending:
        await enqueue_email(
            db,
            user_id=user.id,
            recipient_email=email_plain,
            template_name="welcome",
            subject="Welcome to PIGGY VAULT",
            priority=EmailPriority.GENERAL,
            context={"username": user.username},
        )
    if not was_pending:
        await enqueue_email(
            db,
            user_id=user.id,
            recipient_email=email_plain,
            template_name="new_device_login",
            subject="New Sign-In to Your PIGGY VAULT Account",
            priority=EmailPriority.SECURITY,
            context={"username": user.username, "device_label": new_session.device_label},
        )
    if had_prior_session:
        await event_bus.publish(
            db,
            user_id=user.id,
            event_type="session.terminated",
            payload={"reason": "new_device_login", "new_session_id": str(session_id)},
        )
        await enqueue_email(
            db,
            user_id=user.id,
            recipient_email=email_plain,
            template_name="previous_session_terminated",
            subject="Previous session signed out",
            priority=EmailPriority.SECURITY,
            context={"username": user.username, "reason": "Signed in on a new device"},
        )
        await create_notification(
            db,
            user_id=user.id,
            category="security",
            title="New device sign-in",
            body="Your previous browser session was terminated due to single-device enforcement.",
            severity="warning",
        )

    await record_audit_log(
        db,
        actor_user_id=user.id,
        action="auth.login_success",
        resource_type="auth_session",
        resource_id=str(session_id),
        ip_addr=ip_addr,
    )
    roles = await get_user_roles(db, user.id)
    csrf_token = generate_csrf_token(str(session_id))
    return raw_token, csrf_token, user, roles


async def validate_active_session(
    db: AsyncSession,
    *,
    raw_token: str,
    is_meaningful_activity: bool = True,
) -> tuple[AuthSession, User, list[str]]:
    if not raw_token:
        raise AuthenticationError("Session token missing.")
    digest = compute_session_digest(raw_token)
    rows = (await db.execute(select(AuthSession, User, Role.name)
        .join(User, User.id == AuthSession.user_id)
        .outerjoin(UserRoleAssignment, UserRoleAssignment.user_id == User.id)
        .outerjoin(Role, Role.id == UserRoleAssignment.role_id)
        .where(AuthSession.token_digest == digest))).all()
    if not rows:
        raise AuthenticationError("Invalid session.")
    sess, user, _ = rows[0]
    roles = [row[2] for row in rows if row[2] is not None]

    now = datetime.now(timezone.utc)
    if sess.revoked_at is not None:
        raise AuthenticationError("Session has been revoked.", code="SESSION_REVOKED")
    if now > _as_utc(sess.idle_expires_at):
        sess.revoked_at = now
        sess.revocation_reason = "idle_timeout_5d"
        await db.flush()
        raise AuthenticationError("Session expired due to 5 days of inactivity.", code="SESSION_IDLE_EXPIRED")
    if now > _as_utc(sess.absolute_expires_at):
        sess.revoked_at = now
        sess.revocation_reason = "absolute_timeout_30d"
        await db.flush()
        raise AuthenticationError("Session reached maximum lifetime.", code="SESSION_ABSOLUTE_EXPIRED")

    if user.status != AccountStatus.ACTIVE.value:
        raise ForbiddenError("Account is not active.", code="ACCOUNT_SUSPENDED")

    # Background polling / SSE heartbeats MUST NOT extend inactivity expiration
    if is_meaningful_activity:
        elapsed = (now - _as_utc(sess.last_activity_at)).total_seconds()
        if elapsed >= settings.SESSION_ACTIVITY_WRITE_INTERVAL_SECONDS:
            sess.last_activity_at = now
            sess.idle_expires_at = now + timedelta(seconds=settings.SESSION_IDLE_TIMEOUT_SECONDS)
            await db.flush()

    return sess, user, roles


def _derive_device_label(user_agent: Optional[str]) -> str:
    ua = (user_agent or "").lower()
    if "edg" in ua:
        browser = "Edge"
    elif "chrome" in ua:
        browser = "Chrome"
    elif "firefox" in ua:
        browser = "Firefox"
    elif "safari" in ua:
        browser = "Safari"
    else:
        browser = "Web Browser"
    if "windows" in ua:
        os_name = "Windows"
    elif "mac" in ua:
        os_name = "macOS"
    elif "linux" in ua:
        os_name = "Linux"
    elif "android" in ua:
        os_name = "Android"
    elif "iphone" in ua or "ipad" in ua:
        os_name = "iOS"
    else:
        os_name = "Device"
    return f"{browser} on {os_name}"
