# Browser Regression Report

- **Test**: `tests/browser/test_ui_e2e.py::test_frontend_loads_without_vite_and_completes_passwordless_flow`
- **Tool**: Playwright headless Chromium against live Uvicorn FastAPI server.
- **Verified Behaviors**:
  - `/login` renders with zero Vite/Node runtime and zero password inputs.
  - Light/Dark theme toggle updates `data-theme` attribute cleanly.
  - History API SPA navigation to `/register` preserves `window.__spaMarker` (no full-page reload).
  - Investor self-registration + 8-cell OTP verification redirects into `/investor/overview` without reload.
  - 375px mobile responsive layout renders mobile menu button cleanly.
  - **0 page errors, 0 console errors.**
