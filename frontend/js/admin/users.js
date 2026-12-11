/**
 * Admin User Management (Non-Custodial: Access Control Only).
 */
import { api } from "../api/client.js";
import { clear, el, fmtDateTime, renderPageSkeleton, showModal, showToast } from "../utils/dom.js";

export async function render(container) {
  renderPageSkeleton(container, "list");
  const res = await api.get("/admin/users?limit=100");
  clear(container);
  const users = res.items || [];

  const suspendModal = (user) => {
    const reasonInput = el("input", { type: "text", class: "form-input", placeholder: "Compliance review / user request", required: true });
    showModal({
      title: `Suspend ${user.username}`,
      bodyNode: el("div", {}, [
        el("p", { class: "text-sm text-muted", style: "margin-bottom:12px;", text: "Suspending blocks platform login and revokes active sessions. On-chain funds remain controlled by the user's wallet." }),
        el("div", { class: "form-field" }, [el("label", { class: "form-label", text: "Suspension Reason" }), reasonInput]),
      ]),
      actions: [
        { label: "Cancel", class: "btn btn-secondary", onClick: (close) => close() },
        {
          label: "Confirm Suspension",
          class: "btn btn-danger",
          onClick: async (close) => {
            try {
              await api.post(`/admin/users/${user.id}/suspend`, { reason: reasonInput.value.trim() || "Administrative suspension" });
              showToast("User suspended and active sessions revoked.", "warning");
              close();
              await render(container);
            } catch (err) {
              showToast(err.message || "Suspension failed.", "danger");
            }
          },
        },
      ],
    });
  };

  container.appendChild(
    el("div", { class: "card" }, [
      el("div", { class: "card-header" }, el("h2", { class: "section-title", text: "Platform Users" })),
      el("div", { class: "table-wrap" }, [
        el("table", { class: "data-table" }, [
          el("thead", {}, el("tr", {}, [
            el("th", { text: "Username" }),
            el("th", { text: "Full Name" }),
            el("th", { text: "Email" }),
            el("th", { text: "Status" }),
            el("th", { text: "Last Login" }),
            el("th", { text: "Action" }),
          ])),
          el(
            "tbody",
            {},
            users.map((u) =>
              el("tr", {}, [
                el("td", { style: "font-weight:600;", text: u.username }),
                el("td", { text: u.full_name }),
                el("td", { class: "text-xs", text: u.email }),
                el("td", {}, el("span", { class: `badge ${u.status === "active" ? "badge-success" : u.status === "suspended" ? "badge-danger" : "badge-warning"}`, text: u.status })),
                el("td", { class: "text-xs text-muted", text: fmtDateTime(u.last_login_at) }),
                el("td", {}, u.status === "suspended"
                  ? el("button", { type: "button", class: "btn btn-secondary btn-sm", onclick: async () => { await api.post(`/admin/users/${u.id}/restore`, {}); showToast("User restored.", "success"); await render(container); } }, "Restore")
                  : el("button", { type: "button", class: "btn btn-danger btn-sm", onclick: () => suspendModal(u) }, "Suspend")),
              ])
            )
          ),
        ]),
      ]),
    ])
  );
}
