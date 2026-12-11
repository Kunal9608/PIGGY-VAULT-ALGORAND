/**
 * Investor Notification Center.
 */
import { api } from "../api/client.js";
import { store } from "../store/store.js";
import { clear, el, fmtDateTime, renderPageSkeleton, showToast } from "../utils/dom.js";

export async function render(container) {
  renderPageSkeleton(container, "list");
  const res = await api.get("/notifications");
  clear(container);
  store.setState({ notifications: res.items || [], unreadCount: res.unread_count || 0 });
  const items = res.items || [];

  container.appendChild(
    el("div", { class: "card" }, [
      el("div", { class: "card-header" }, [
        el("h2", { class: "section-title", text: `Notifications (${res.unread_count} unread)` }),
        el(
          "button",
          {
            type: "button",
            class: "btn btn-secondary btn-sm",
            onclick: async () => {
              await api.post("/notifications/read-all", {});
              showToast("All notifications marked as read.", "success");
              await render(container);
            },
          },
          "Mark All Read"
        ),
      ]),
      el(
        "div",
        { class: "card-body" },
        items.length === 0
          ? el("p", { class: "text-sm text-muted", text: "No notifications yet." })
          : el(
              "div",
              { style: "display:flex;flex-direction:column;gap:10px;" },
              items.map((n) =>
                el("div", { style: "padding:12px;border:1px solid var(--border);border-radius:8px;display:flex;justify-content:space-between;gap:12px;" }, [
                  el("div", {}, [
                    el("div", { style: "display:flex;align-items:center;gap:8px;" }, [
                      el("strong", { text: n.title }),
                      !n.is_read ? el("span", { class: "badge badge-info", text: "Unread" }) : null,
                    ]),
                    el("p", { class: "text-sm text-muted", style: "margin-top:4px;", text: n.body }),
                  ]),
                  el("span", { class: "text-xs text-faint", text: fmtDateTime(n.created_at) }),
                ])
              )
            )
      ),
    ])
  );
}
