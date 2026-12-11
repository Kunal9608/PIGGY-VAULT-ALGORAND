/**
 * Enterprise Admin Overview Console.
 */
import { api } from "../api/client.js";
import { clear, el, renderPageSkeleton } from "../utils/dom.js";

export async function render(container, { navigate }) {
  renderPageSkeleton(container, "dashboard");
  const [ov, diag] = await Promise.all([
    api.get("/admin/overview"),
    api.get("/admin/health/diagnostics"),
  ]);
  clear(container);

  container.appendChild(
    el("div", { class: "banner banner-info" }, [
      el("span", {
        text: "Governance Notice: Admin controls affect platform access and monitoring only. Administrators cannot withdraw, unlock, or modify investor-owned on-chain funds.",
      }),
    ])
  );

  container.appendChild(
    el("div", { class: "kpi-grid" }, [
      el("div", { class: "kpi-card" }, [
        el("div", { class: "kpi-label", text: "Registered Users" }),
        el("div", { class: "kpi-value tabular", text: String(ov.total_users) }),
        el("div", { class: "kpi-sub", text: `${ov.active_investors} active accounts` }),
      ]),
      el("div", { class: "kpi-card" }, [
        el("div", { class: "kpi-label", text: "Verified Wallets & Vaults" }),
        el("div", { class: "kpi-value tabular", text: String(ov.active_vaults) }),
        el("div", { class: "kpi-sub", text: `${ov.linked_wallets} linked wallets` }),
      ]),
      el("div", { class: "kpi-card" }, [
        el("div", { class: "kpi-label", text: "Confirmed Movements" }),
        el("div", { class: "kpi-value tabular", text: `${ov.confirmed_deposits} / ${ov.confirmed_withdrawals}` }),
        el("div", { class: "kpi-sub", text: `Deposits / Withdrawals · ${ov.pending_transactions} pending` }),
      ]),
      el("div", { class: "kpi-card" }, [
        el("div", { class: "kpi-label", text: "Reconciliation Alerts" }),
        el("div", { class: `kpi-value tabular ${ov.open_reconciliation_findings > 0 ? "text-danger" : "text-success"}`, text: String(ov.open_reconciliation_findings) }),
        el("div", { class: "kpi-sub", text: `DB: ${diag.database} · Algod: ${diag.algod}` }),
      ]),
    ])
  );

  container.appendChild(
    el("div", { class: "grid-3" }, [
      el("div", { class: "card card-body" }, [
        el("h3", { class: "section-title", text: "User Access & Sessions" }),
        el("p", { class: "text-sm text-muted", style: "margin:8px 0 14px;", text: "Search users, inspect verification state, suspend or restore platform access." }),
        el("button", { type: "button", class: "btn btn-secondary btn-sm", onclick: () => navigate("/admin/users") }, "Manage Users"),
      ]),
      el("div", { class: "card card-body" }, [
        el("h3", { class: "section-title", text: "Financial & Reconciliation" }),
        el("p", { class: "text-sm text-muted", style: "margin:8px 0 14px;", text: "Monitor vaults, transactions, on-chain escrow liquidity, and reconciliation runs." }),
        el("button", { type: "button", class: "btn btn-secondary btn-sm", onclick: () => navigate("/admin/monitoring") }, "Open Monitoring"),
      ]),
      el("div", { class: "card card-body" }, [
        el("h3", { class: "section-title", text: "Operations & Audit Logs" }),
        el("p", { class: "text-sm text-muted", style: "margin:8px 0 14px;", text: "Inspect worker queues, Brevo delivery status, and tamper-evident audit trails." }),
        el("button", { type: "button", class: "btn btn-secondary btn-sm", onclick: () => navigate("/admin/health") }, "Inspect Health"),
      ]),
    ])
  );
}
