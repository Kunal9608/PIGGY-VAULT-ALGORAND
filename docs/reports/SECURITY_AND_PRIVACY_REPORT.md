# Security & Privacy Report

- **HTTP Hardening**: `SecurityHeadersAndCorrelationMiddleware` enforces CSP, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`, HSTS in production, request size limit (1MB), and global/financial/OTP rate limits.
- **Static & API Isolation**: FastAPI mounts only explicit `frontend/` subdirectories; `/.env` cannot be read over HTTP; missing `/api/v1/*` paths return JSON 404 (never HTML fallback).
- **Linter**: `ruff check backend blockchain scripts tests` passed with 0 errors.
