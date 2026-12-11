"""Brevo Transactional Email API integration and webhook verification."""
from __future__ import annotations

import hashlib
import hmac
import html as html_lib
import re
from pathlib import Path
from typing import Any, Optional

import httpx
from jinja2 import Environment, FileSystemLoader, select_autoescape

from backend.app.core.config import settings
from backend.app.core.logging import logger

TEMPLATES_DIR = Path(__file__).resolve().parents[2] / "templates" / "emails"

_jinja_env = Environment(
    loader=FileSystemLoader(str(TEMPLATES_DIR)),
    autoescape=select_autoescape(["html", "xml"]),
)


class BrevoClient:
    API_URL = "https://api.brevo.com/v3/smtp/email"
    _http: Optional[httpx.AsyncClient] = None

    def _client(self) -> httpx.AsyncClient:
        if self._http is None or self._http.is_closed:
            self._http = httpx.AsyncClient(timeout=settings.EMAIL_REQUEST_TIMEOUT_SECONDS)
        return self._http

    def render_template(self, template_name: str, context: dict[str, Any]) -> str:
        tpl_path = TEMPLATES_DIR / f"{template_name}.html"
        if not tpl_path.exists():
            tpl_path = TEMPLATES_DIR / "base_notification.html"
        template = _jinja_env.get_template(tpl_path.name)
        merged = {
            "app_name": settings.APP_NAME,
            "app_base_url": settings.APP_BASE_URL,
            **context,
        }
        return template.render(**merged)

    async def send_transactional_email(
        self,
        *,
        to_email: str,
        to_name: str,
        subject: str,
        html_content: str,
        tags: Optional[list[str]] = None,
    ) -> tuple[bool, Optional[str], Optional[str]]:
        """Send via Brevo API. Returns (accepted, brevo_message_id, error_message)."""
        if not settings.EMAIL_ENABLED:
            logger.info("Email delivery disabled by configuration", extra={"operation": "brevo.skip"})
            return True, "disabled-local", None

        if not settings.BREVO_API_KEY:
            return False, None, "BREVO_API_KEY is not configured."

        plain_text = re.sub(r"<style[^>]*>.*?</style>", " ", html_content, flags=re.S | re.I)
        plain_text = re.sub(r"<[^>]+>", " ", plain_text)
        plain_text = re.sub(r"\s+", " ", html_lib.unescape(plain_text)).strip()

        payload = {
            "sender": {"name": settings.BREVO_SENDER_NAME, "email": settings.BREVO_SENDER_EMAIL},
            "replyTo": {"name": settings.BREVO_SENDER_NAME, "email": settings.BREVO_SENDER_EMAIL},
            "to": [{"email": to_email, "name": to_name or to_email}],
            "subject": subject,
            "htmlContent": html_content,
            "textContent": plain_text,
            "tags": tags or ["piggy-vault-v2"],
        }
        headers = {
            "accept": "application/json",
            "content-type": "application/json",
            "api-key": settings.BREVO_API_KEY,
        }
        try:
            resp = await self._client().post(self.API_URL, json=payload, headers=headers)
            if resp.status_code == 429:
                return False, None, "Brevo rate limit (429)."
            if resp.status_code >= 400:
                return False, None, f"Brevo HTTP {resp.status_code}"
            data = resp.json()
            return True, data.get("messageId"), None
        except Exception as exc:
            return False, None, f"Brevo transport error: {type(exc).__name__}"

    @staticmethod
    def verify_webhook_authenticity(raw_body: bytes, header_signature: Optional[str], bearer_secret: Optional[str]) -> bool:
        expected = (settings.BREVO_WEBHOOK_SECRET or "").strip()
        if not expected:
            return not settings.is_strict_env
        if bearer_secret and hmac.compare_digest(bearer_secret.strip(), expected):
            return True
        if header_signature:
            digest = hmac.new(expected.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
            return hmac.compare_digest(header_signature.strip(), digest)
        return False


brevo_client = BrevoClient()
