"""Algorand Algod/Indexer async client, signature verification, and transaction inspection."""
from __future__ import annotations

import base64
from typing import Any, Optional

import httpx
from algosdk import encoding, logic, util

from backend.app.core.config import settings
from backend.app.core.logging import logger


class AlgorandClient:
    def _algod_headers(self) -> dict[str, str]:
        if settings.ALGORAND_ALGOD_TOKEN:
            return {"X-Algo-API-Token": settings.ALGORAND_ALGOD_TOKEN}
        return {}

    def _indexer_headers(self) -> dict[str, str]:
        if settings.ALGORAND_INDEXER_TOKEN:
            return {"X-Indexer-API-Token": settings.ALGORAND_INDEXER_TOKEN}
        return {}

    async def check_algod_health(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                r = await client.get(f"{settings.ALGORAND_ALGOD_URL}/v2/status", headers=self._algod_headers())
                return r.status_code == 200
        except Exception:
            return False

    async def check_indexer_health(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                r = await client.get(f"{settings.ALGORAND_INDEXER_URL}/health", headers=self._indexer_headers())
                return r.status_code == 200
        except Exception:
            return False

    async def get_suggested_params(self) -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=10.0) as client:
            r = await client.get(
                f"{settings.ALGORAND_ALGOD_URL}/v2/transactions/params",
                headers=self._algod_headers(),
            )
            r.raise_for_status()
            return r.json()

    async def get_account_info(self, address: str) -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=10.0) as client:
            r = await client.get(
                f"{settings.ALGORAND_ALGOD_URL}/v2/accounts/{address}",
                headers=self._algod_headers(),
            )
            r.raise_for_status()
            return r.json()

    async def get_application_info(self, app_id: int) -> Optional[dict[str, Any]]:
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                r = await client.get(
                    f"{settings.ALGORAND_ALGOD_URL}/v2/applications/{app_id}",
                    headers=self._algod_headers(),
                )
                if r.status_code == 404:
                    return None
                r.raise_for_status()
                return r.json()
        except Exception as exc:
            logger.warning("Failed fetching app %s: %s", app_id, type(exc).__name__)
            return None

    async def get_application_boxes(self, app_id: int) -> list[dict[str, Any]]:
        async with httpx.AsyncClient(timeout=10.0) as client:
            r = await client.get(
                f"{settings.ALGORAND_ALGOD_URL}/v2/applications/{app_id}/boxes",
                headers=self._algod_headers(),
            )
            r.raise_for_status()
            return r.json().get("boxes", [])

    async def get_box_value(self, app_id: int, box_name_b64: str) -> Optional[bytes]:
        async with httpx.AsyncClient(timeout=10.0) as client:
            r = await client.get(
                f"{settings.ALGORAND_ALGOD_URL}/v2/applications/{app_id}/box",
                params={"name": f"b64:{box_name_b64}"},
                headers=self._algod_headers(),
            )
            if r.status_code == 404:
                return None
            r.raise_for_status()
            val_b64 = r.json().get("value")
            return base64.b64decode(val_b64) if val_b64 else None

    async def get_pending_transaction(self, tx_id: str) -> Optional[dict[str, Any]]:
        async with httpx.AsyncClient(timeout=10.0) as client:
            r = await client.get(
                f"{settings.ALGORAND_ALGOD_URL}/v2/transactions/pending/{tx_id}",
                headers=self._algod_headers(),
            )
            if r.status_code == 404:
                return None
            r.raise_for_status()
            return r.json()

    async def get_indexer_transaction(self, tx_id: str) -> Optional[dict[str, Any]]:
        async with httpx.AsyncClient(timeout=10.0) as client:
            r = await client.get(
                f"{settings.ALGORAND_INDEXER_URL}/v2/transactions/{tx_id}",
                headers=self._indexer_headers(),
            )
            if r.status_code == 404:
                return None
            r.raise_for_status()
            return r.json().get("transaction")

    async def get_indexer_app_transactions(self, app_id: int, min_round: int = 0) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"application-id": app_id, "limit": 100}
        if min_round > 0:
            params["min-round"] = min_round
        async with httpx.AsyncClient(timeout=15.0) as client:
            r = await client.get(
                f"{settings.ALGORAND_INDEXER_URL}/v2/transactions",
                params=params,
                headers=self._indexer_headers(),
            )
            r.raise_for_status()
            return r.json().get("transactions", [])

    @staticmethod
    def is_valid_address(address: str) -> bool:
        try:
            return bool(address and encoding.is_valid_address(address))
        except Exception:
            return False

    @staticmethod
    def app_address(app_id: int) -> str:
        return logic.get_application_address(app_id)

    @staticmethod
    def verify_wallet_signature(wallet_address: str, message: str, signature_b64: str) -> bool:
        """Verify ed25519 signature over challenge bytes (supports ARC-60/SIWA or raw message)."""
        try:
            if not encoding.is_valid_address(wallet_address):
                return False
            msg_bytes = message.encode("utf-8")
            # algosdk.util.verify_bytes expects base64 string signature over MX-prefixed bytes
            if util.verify_bytes(msg_bytes, signature_b64, wallet_address):
                return True
            # Fallback for raw nacl/ed25519 signData without MX prefix
            from nacl.signing import VerifyKey
            sig_bytes = base64.b64decode(signature_b64)
            pk_bytes = encoding.decode_address(wallet_address)
            VerifyKey(pk_bytes).verify(msg_bytes, sig_bytes)
            return True
        except Exception:
            return False


algorand_client = AlgorandClient()
