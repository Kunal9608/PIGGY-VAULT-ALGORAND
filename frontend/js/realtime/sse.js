/**
 * Authorized Server-Sent Events (SSE) client with exponential backoff & multi-tab coordination.
 */
import { store } from "../store/store.js";
import { showToast } from "../utils/dom.js";

let source = null;
let reconnectAttempt = 0;
let reconnectTimer = null;
const tabChannel = typeof BroadcastChannel !== "undefined" ? new BroadcastChannel("piggyvault_realtime") : null;

if (tabChannel) {
  tabChannel.onmessage = (ev) => {
    if (ev.data?.type === "session.terminated") {
      stopRealtime();
      store.clearSession();
      window.dispatchEvent(new CustomEvent("piggy:session-ended", { detail: ev.data }));
    }
  };
}

export function startRealtime() {
  if (source || !store.state.user) return;
  const lastId = store.state.lastEventId || 0;
  source = new EventSource(`/api/v1/events/stream?lastEventId=${lastId}`, { withCredentials: true });
  store.setState({ sseStatus: "connecting" });

  source.addEventListener("connected", () => {
    reconnectAttempt = 0;
    store.setState({ sseStatus: "connected" });
  });

  const handleBusinessEvent = (ev) => {
    if (ev.lastEventId) {
      store.setState({ lastEventId: Number(ev.lastEventId) || store.state.lastEventId });
    }
    let parsed = {};
    try {
      parsed = JSON.parse(ev.data || "{}");
    } catch {
      return;
    }

    if (ev.type === "session.terminated" || ev.type === "account.suspended") {
      stopRealtime();
      store.clearSession();
      tabChannel?.postMessage({ type: "session.terminated", reason: parsed?.data?.reason });
      window.dispatchEvent(new CustomEvent("piggy:session-ended", { detail: { message: "Session ended on another device or by security policy." } }));
      return;
    }

    if (ev.type === "notification.created") {
      const n = parsed.data;
      if (n) {
        store.setState({
          notifications: [n, ...store.state.notifications],
          unreadCount: store.state.unreadCount + 1,
        });
        showToast(n.title, n.severity === "warning" ? "warning" : n.severity === "success" ? "success" : "info");
      }
    }

    window.dispatchEvent(new CustomEvent("piggy:realtime", { detail: { type: ev.type, payload: parsed } }));
  };

  for (const eventName of [
    "session.terminated",
    "account.suspended",
    "notification.created",
    "wallet.linked",
    "transaction.pending",
    "transaction.confirmed",
    "reconciliation.alert",
  ]) {
    source.addEventListener(eventName, handleBusinessEvent);
  }

  source.onerror = () => {
    stopRealtime(false);
    if (!store.state.user) return;
    const delayMs = Math.min(30000, 1000 * Math.pow(2, reconnectAttempt));
    reconnectAttempt += 1;
    store.setState({ sseStatus: "reconnecting" });
    reconnectTimer = setTimeout(() => {
      reconnectTimer = null;
      startRealtime();
    }, delayMs);
  };
}

export function stopRealtime(clearTimer = true) {
  if (clearTimer && reconnectTimer) {
    clearTimeout(reconnectTimer);
    reconnectTimer = null;
  }
  if (source) {
    source.close();
    source = null;
  }
  store.setState({ sseStatus: "disconnected" });
}
