/**
 * PIGGY VAULT V2.0 — Main Application Bootstrapper (Zero Vite, Native ES Modules).
 */
import "./core/theme.js";
import { api } from "./api/client.js";
import { startRealtime, stopRealtime } from "./realtime/sse.js";
import { navigate, renderCurrentRoute } from "./router/router.js";
import { store } from "./store/store.js";
import { showToast } from "./utils/dom.js";
import { restoreWalletSession } from "./wallet/pera.js";

async function bootstrap() {
  // Fetch price quote in background so external API latency never blocks UI render
  api
    .get("/prices/algo-inr", { skipAuthRedirect: true })
    .then((price) => store.setState({ priceQuote: price }))
    .catch(() => {});

  const [pubRes, meRes] = await Promise.allSettled([
    api.get("/config/public", { skipAuthRedirect: true }),
    api.get("/auth/session", { skipAuthRedirect: true }),
  ]);

  if (pubRes.status === "fulfilled") {
    store.setState({ publicConfig: pubRes.value });
  }

  if (meRes.status === "fulfilled" && meRes.value?.authenticated) {
    store.setState({ user: meRes.value.user, csrfToken: meRes.value.csrf_token });
    startRealtime();
  } else {
    store.clearSession();
  }

  restoreWalletSession().catch(() => {});

  window.addEventListener("piggy:session-ended", (ev) => {
    stopRealtime();
    store.clearSession();
    showToast(ev.detail?.message || "Your session has ended. Please sign in again.", "warning");
    navigate("/login", { replace: true });
  });

  store.setState({ initialized: true });
  try {
    await renderCurrentRoute();
  } catch (err) {
    const root = document.getElementById("app-root");
    if (root) {
      root.innerHTML = `<div style="padding:2rem;font-family:system-ui,sans-serif;">
        <h2>Unable to load PIGGY VAULT</h2>
        <p>${err?.message || "Unexpected application error."}</p>
      </div>`;
    }
  }
}

bootstrap();
