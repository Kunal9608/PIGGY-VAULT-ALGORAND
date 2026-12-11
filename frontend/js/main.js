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

  if (store.state.user) restoreWalletSession().catch(() => {});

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
      const message = document.createElement("p");
      message.textContent = err?.message || "Unable to load PIGGY VAULT.";
      root.replaceChildren(message);
    }
  }
}

bootstrap();
