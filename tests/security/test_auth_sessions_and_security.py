"""Security, authentication, single-device session, RBAC, and anti-enumeration tests."""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pytest
from sqlalchemy import select, update

from backend.app.core.config import settings
from backend.app.core.encryption import compute_session_digest, decrypt_field, decrypt_otp_outbox_payload
from backend.app.models.auth import AuthChallenge, AuthSession
from backend.app.models.comms_audit import EmailOutbox


async def _queued_otp(db, challenge_id):
    item = (await db.execute(select(EmailOutbox).where(
        EmailOutbox.dedup_key == f"otp:{challenge_id}"
    ))).scalar_one()
    assert item.status == "pending"
    payload = json.loads(decrypt_field(item.payload_encrypted, aad=str(item.id)))
    return decrypt_otp_outbox_payload(payload["otp_enc"], str(item.id))


async def _capture_otp_and_register(client, db_session, username: str, email: str):
    # Request must not call the email provider; worker delivers committed outbox.
    with patch("backend.app.integrations.brevo.client.BrevoClient.send_transactional_email",
               side_effect=AssertionError("OTP delivery must not block HTTP requests")):
        resp = await client.post(
            "/api/v1/auth/register",
            json={"full_name": "Test Investor", "username": username, "email": email,
                  "terms_accepted": True, "privacy_accepted": True},
        )
    assert resp.status_code == 202
    challenge_id = resp.json()["challenge_id"]
    return challenge_id, await _queued_otp(db_session, challenge_id)


@pytest.mark.security
async def test_registration_otp_single_device_session_and_5day_idle(client, db_session):
    ch_id, otp = await _capture_otp_and_register(client, db_session, "alice_v2", "alice@example.com")

    # Wrong OTP increments attempts
    bad = await client.post(
        "/api/v1/auth/otp/verify",
        json={"challenge_id": ch_id, "otp_code": "ZZZZZZZZ", "purpose": "register"},
    )
    assert bad.status_code == 401
    challenge = await db_session.get(AuthChallenge, uuid.UUID(ch_id))
    assert challenge.attempts == 1

    # Valid OTP logs in Device A
    ok = await client.post(
        "/api/v1/auth/otp/verify",
        json={"challenge_id": ch_id, "otp_code": otp, "purpose": "register"},
        headers={"User-Agent": "Chrome Windows"},
    )
    assert ok.status_code == 200
    body_a = ok.json()
    assert body_a["authenticated"] is True
    assert body_a["redirect_to"] == "/investor/overview"
    cookie_a = ok.cookies.get(settings.SESSION_COOKIE_NAME)
    assert cookie_a

    # Replay of same OTP fails
    replay = await client.post(
        "/api/v1/auth/otp/verify",
        json={"challenge_id": ch_id, "otp_code": otp, "purpose": "register"},
    )
    assert replay.status_code == 401

    # Device A works
    me_a = await client.get("/api/v1/auth/me", cookies={settings.SESSION_COOKIE_NAME: cookie_a})
    assert me_a.status_code == 200

    # Device B requests login OTP and logs in -> Device A MUST be revoked immediately
    # Bypass cooldown on challenge for immediate login test
    await db_session.execute(update(AuthChallenge).values(resend_available_at=datetime.now(timezone.utc) - timedelta(seconds=10)))
    await db_session.commit()

    with patch("backend.app.integrations.brevo.client.BrevoClient.send_transactional_email",
               side_effect=AssertionError("OTP delivery must be queued")):
        req_b = await client.post("/api/v1/auth/otp/request", json={"identifier": "alice_v2", "purpose": "login"})
    assert req_b.status_code == 202
    otp_b = await _queued_otp(db_session, req_b.json()["challenge_id"])

    ok_b = await client.post(
        "/api/v1/auth/otp/verify",
        json={"challenge_id": req_b.json()["challenge_id"], "otp_code": otp_b, "purpose": "login"},
        headers={"User-Agent": "Firefox Linux"},
    )
    assert ok_b.status_code == 200
    cookie_b = ok_b.cookies.get(settings.SESSION_COOKIE_NAME)
    assert cookie_b != cookie_a

    # Device A token is now immediately invalid
    me_a_after = await client.get("/api/v1/auth/me", cookies={settings.SESSION_COOKIE_NAME: cookie_a})
    assert me_a_after.status_code == 401

    # Passive sync endpoint MUST NOT extend idle expiration
    digest_b = compute_session_digest(cookie_b)
    sess_b = (await db_session.execute(select(AuthSession).where(AuthSession.token_digest == digest_b))).scalar_one()
    old_idle = datetime.now(timezone.utc) + timedelta(hours=1)
    sess_b.idle_expires_at = old_idle
    sess_b.last_activity_at = datetime.now(timezone.utc) - timedelta(days=4)
    await db_session.commit()

    sync_res = await client.get("/api/v1/events/sync", cookies={settings.SESSION_COOKIE_NAME: cookie_b})
    assert sync_res.status_code == 200
    await db_session.refresh(sess_b)
    assert sess_b.idle_expires_at.replace(tzinfo=None) == old_idle.replace(tzinfo=None)

    # Simulate > 5 days inactivity -> expired
    sess_b.idle_expires_at = datetime.now(timezone.utc) - timedelta(seconds=5)
    await db_session.commit()
    expired_res = await client.get("/api/v1/auth/me", cookies={settings.SESSION_COOKIE_NAME: cookie_b})
    assert expired_res.status_code == 401


@pytest.mark.security
async def test_anti_enumeration_csrf_rbac_and_static_isolation(client, db_session):
    # Account enumeration returns identical 202 for nonexistent user
    res_unknown = await client.post("/api/v1/auth/otp/request", json={"identifier": "nobody_exists_999@example.com"})
    assert res_unknown.status_code == 202

    # Missing API route returns JSON 404, NEVER HTML
    res_api_404 = await client.get("/api/v1/does-not-exist")
    assert res_api_404.status_code == 404
    assert res_api_404.headers["content-type"].startswith("application/json")

    # Root .env cannot be accessed via HTTP
    res_env = await client.get("/.env")
    assert res_env.status_code in {200, 404}
    assert "DATA_ENCRYPTION_KEY" not in res_env.text
    assert "APP_SECRET_KEY" not in res_env.text

    # Investor cannot access admin routes or mutate without CSRF
    ch_id, otp = await _capture_otp_and_register(client, db_session, "bob_inv", "bob@example.com")
    ok = await client.post("/api/v1/auth/otp/verify", json={"challenge_id": ch_id, "otp_code": otp, "purpose": "register"})
    cookie = ok.cookies.get(settings.SESSION_COOKIE_NAME)
    csrf = ok.json()["csrf_token"]

    admin_res = await client.get("/api/v1/admin/overview", cookies={settings.SESSION_COOKIE_NAME: cookie})
    assert admin_res.status_code == 403

    no_csrf = await client.post("/api/v1/notifications/read-all", json={}, cookies={settings.SESSION_COOKIE_NAME: cookie})
    assert no_csrf.status_code == 403

    with_csrf = await client.post(
        "/api/v1/notifications/read-all",
        json={},
        cookies={settings.SESSION_COOKIE_NAME: cookie},
        headers={"X-CSRF-Token": csrf},
    )
    assert with_csrf.status_code == 200
    assert with_csrf.headers.get("X-Content-Type-Options") == "nosniff"
    assert with_csrf.headers.get("X-Frame-Options") == "DENY"


@pytest.mark.security
async def test_otp_purpose_and_persisted_lockout(client, db_session):
    challenge_id, otp = await _capture_otp_and_register(client, db_session, "lockout_v3", "lockout@example.com")
    wrong_purpose = await client.post("/api/v1/auth/otp/verify", json={
        "challenge_id": challenge_id, "otp_code": otp, "purpose": "login"
    })
    assert wrong_purpose.status_code == 401
    wrong = "A2A2A2A2" if otp != "A2A2A2A2" else "B3B3B3B3"
    for _ in range(settings.OTP_MAX_ATTEMPTS):
        resp = await client.post("/api/v1/auth/otp/verify", json={
            "challenge_id": challenge_id, "otp_code": wrong, "purpose": "register"
        })
        assert resp.status_code == 401
    challenge = await db_session.get(AuthChallenge, uuid.UUID(challenge_id))
    assert challenge.attempts == settings.OTP_MAX_ATTEMPTS
    assert challenge.invalidated_at is not None
    response = await client.post("/api/v1/auth/otp/verify", json={
        "challenge_id": challenge_id, "otp_code": otp, "purpose": "register"
    })
    assert response.status_code == 401
