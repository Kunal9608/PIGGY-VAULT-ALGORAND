/**
 * Investor Session & Security Controls.
 */
import { api } from "../api/client.js";
import { clear, el, fmtDateTime, renderPageSkeleton } from "../utils/dom.js";

export async function render(container) {
  renderPageSkeleton(container, "list");
  const res = await api.get("/users/sessions");
  clear(container);
  const sessions = res.items || [];

  container.appendChild(
    el("div", { class: "banner banner-info" }, [
      el("span", { text: "Single-Device Policy: Only 1 active browser session is permitted per account. Inactive sessions expire automatically after 5 days." }),
    ])
  );

  container.appendChild(
    el("div", { class: "card" }, [
      el("div", { class: "card-header" }, el("h2", { class: "section-title", text: "Session History" })),
      el("div", { class: "table-wrap" }, [
        el("table", { class: "data-table" }, [
          el("thead", {}, el("tr", {}, [
            el("th", { text: "Device" }),
            el("th", { text: "Status" }),
            el("th", { text: "Last Activity" }),
            el("th", { text: "Idle Expiration" }),
          ])),
          el(
            "tbody",
            {},
            sessions.map((s) =>
              el("tr", {}, [
                el("td", { text: s.device_label || "Browser Session" }),
                el("td", {}, el("span", {
                  class: `badge ${s.is_current && !s.revoked_at ? "badge-success" : "badge-neutral"}`,
                  text: s.revoked_at ? `Revoked (${s.revocation_reason || "ended"})` : s.is_current ? "Current Active" : "Active",
                })),
                el("td", { class: "text-xs", text: fmtDateTime(s.last_activity_at) }),
                el("td", { class: "text-xs", text: fmtDateTime(s.idle_expires_at) }),
              ])
            )
          ),
        ]),
      ]),
    ])
  );
}
