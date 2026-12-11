# Brevo Email Delivery Report

- **Provider**: Brevo Transactional API (`https://api.brevo.com/v3/smtp/email`) implemented in `backend/app/integrations/brevo/client.py`.
- **Templates**: 16 Jinja2 HTML templates in `backend/app/templates/emails/` covering all 15 required lifecycle & security events plus base fallback.
- **Priority Outbox**: `EmailPriority` P0 (OTP) dispatches immediately; P1-P3 queue in `email_outbox` with exponential backoff and dead-letter handling.
- **Transient OTP Security**: Outbox OTPs are encrypted with HKDF-derived subkeys (`encrypt_otp_outbox_payload`) and erased immediately after delivery/failure/expiry.
- **Webhooks**: `/api/v1/webhooks/brevo` verifies authenticity and deduplicates delivery events via `email_delivery_events.event_id`.
- **External Credential Required**: `BREVO_API_KEY` and verified `BREVO_SENDER_EMAIL` must be configured in production `.env`.
