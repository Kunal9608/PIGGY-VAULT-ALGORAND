"""Pydantic V2 request and response schemas."""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Literal, Optional

from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    username: str = Field(..., min_length=3, max_length=32)
    email: EmailStr
    terms_accepted: bool
    privacy_accepted: bool


class OtpRequestPayload(BaseModel):
    identifier: str = Field(..., min_length=3, max_length=160)
    purpose: Literal["login", "register", "sensitive_op"] = "login"


class OtpVerifyPayload(BaseModel):
    identifier: Optional[str] = Field(default=None, max_length=160)
    challenge_id: Optional[str] = Field(default=None, max_length=64)
    otp_code: str = Field(..., min_length=8, max_length=16)
    purpose: Literal["login", "register", "sensitive_op"] = "login"


class UserSettingsUpdate(BaseModel):
    theme_preference: Optional[Literal["light", "dark", "system"]] = None
    display_currency: Optional[Literal["INR", "ALGO"]] = None
    email_notifications_enabled: Optional[bool] = None
    deadline_reminders_enabled: Optional[bool] = None
    security_alerts_enabled: Optional[bool] = None


class WalletChallengeRequest(BaseModel):
    wallet_address: str = Field(..., min_length=58, max_length=58)
    intended_action: Literal["link_wallet", "verify_ownership"] = "link_wallet"


class WalletVerifyRequest(BaseModel):
    challenge_id: str
    signature_b64: str = Field(..., min_length=16)
    provider: Literal["pera", "defly", "algosigner"] = "pera"


class CreateVaultIntentRequest(BaseModel):
    wallet_address: str = Field(..., min_length=58, max_length=58)
    name: str = Field(..., min_length=2, max_length=120)
    category: str = Field(default="general", max_length=48)
    icon_name: str = Field(default="vault", max_length=48)
    description: Optional[str] = Field(default=None, max_length=500)
    display_currency: Literal["INR", "ALGO"] = "INR"
    target_microalgo: int = Field(..., gt=0)
    target_inr_snapshot: Optional[Decimal] = Field(default=None, ge=0)
    deadline_at: datetime
    idempotency_key: str = Field(..., min_length=8, max_length=128)


class DepositIntentRequest(BaseModel):
    amount_microalgo: int = Field(..., gt=0)
    idempotency_key: str = Field(..., min_length=8, max_length=128)


class WithdrawIntentRequest(BaseModel):
    idempotency_key: str = Field(..., min_length=8, max_length=128)


class ConfirmTxRequest(BaseModel):
    intent_id: str
    tx_id: str = Field(..., min_length=20, max_length=64)


class SuspendUserRequest(BaseModel):
    reason: str = Field(..., min_length=3, max_length=255)
