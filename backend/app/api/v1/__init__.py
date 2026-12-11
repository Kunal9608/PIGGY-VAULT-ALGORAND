"""API v1 router registry."""
from fastapi import APIRouter

from backend.app.api.v1 import (
    admin,
    auth,
    events,
    health,
    ledger,
    notifications,
    prices,
    transactions,
    users,
    vaults,
    wallets,
)

api_v1_router = APIRouter()
api_v1_router.include_router(health.router)
api_v1_router.include_router(auth.router)
api_v1_router.include_router(users.router)
api_v1_router.include_router(wallets.router)
api_v1_router.include_router(vaults.router)
api_v1_router.include_router(transactions.router)
api_v1_router.include_router(ledger.router)
api_v1_router.include_router(prices.router)
api_v1_router.include_router(notifications.router)
api_v1_router.include_router(events.router)
api_v1_router.include_router(admin.router)
