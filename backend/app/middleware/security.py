"""Security middleware: correlation IDs, size limits, rate limits, CSP/HSTS headers, safe error handling."""
from __future__ import annotations

import time
import uuid

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from backend.app.core.config import settings
from backend.app.core.exceptions import AppError
from backend.app.core.logging import correlation_id_ctx, logger, request_id_ctx
from backend.app.integrations.redis.client import redis_manager


class SecurityHeadersAndCorrelationMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        req_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        corr_id = request.headers.get("X-Correlation-ID") or req_id
        token_req = request_id_ctx.set(req_id)
        token_corr = correlation_id_ctx.set(corr_id)
        started = time.perf_counter()

        try:
            content_length = request.headers.get("content-length")
            if content_length and int(content_length) > settings.MAX_REQUEST_SIZE_BYTES:
                return JSONResponse(
                    status_code=413,
                    content={"error": {"code": "PAYLOAD_TOO_LARGE", "message": "Request body exceeds size limit."}},
                )

            client_ip = request.client.host if request.client else "unknown"
            if request.url.path.startswith(settings.API_PREFIX):
                allowed, retry_after = await redis_manager.check_rate_limit(
                    f"global:{client_ip}",
                    settings.GLOBAL_RATE_LIMIT_PER_MINUTE,
                    60,
                )
                if not allowed:
                    return JSONResponse(
                        status_code=429,
                        headers={"Retry-After": str(retry_after)},
                        content={"error": {"code": "RATE_LIMITED", "message": "Global rate limit exceeded."}},
                    )

            response = await call_next(request)
        finally:
            duration_ms = round((time.perf_counter() - started) * 1000, 2)
            path = request.url.path
            is_noisy = path.startswith(("/css/", "/js/", "/assets/", "/vendor/", "/api/v1/health/"))
            if not is_noisy:
                logger.info(
                    "%s %s",
                    request.method,
                    path,
                    extra={"operation": "http.request", "duration_ms": duration_ms},
                )
            request_id_ctx.reset(token_req)
            correlation_id_ctx.reset(token_corr)

        response.headers["X-Request-ID"] = req_id
        response.headers["X-Correlation-ID"] = corr_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self'; "
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
            "font-src 'self' https://fonts.gstatic.com; "
            "img-src 'self' data:; "
            "connect-src 'self' https://testnet-api.algonode.cloud https://testnet-idx.algonode.cloud "
            "https://*.perawallet.app wss://*.perawallet.app "
            "wss://*.walletconnect.org wss://*.walletconnect.com https://*.walletconnect.org https://*.walletconnect.com; "
            "frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
        )
        if settings.is_production:
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return response


async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "code": exc.code,
                "message": exc.message,
                "details": exc.details,
                "request_id": request_id_ctx.get(),
            }
        },
    )


async def unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.error("Unhandled server error: %s", type(exc).__name__, extra={"operation": "http.error", "error_code": "INTERNAL_ERROR"})
    return JSONResponse(
        status_code=500,
        content={
            "error": {
                "code": "INTERNAL_ERROR",
                "message": "An unexpected internal error occurred.",
                "request_id": request_id_ctx.get(),
            }
        },
    )
