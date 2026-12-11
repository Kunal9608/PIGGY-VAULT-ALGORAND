/**
 * Admin Financial Monitoring & Blockchain Reconciliation Console.
 */
import { api } from "../api/client.js";
import { clear, el, fmtAlgo, fmtDateTime, renderPageSkeleton, showToast } from "../utils/dom.js";

export async function render(container) {
  renderPageSkeleton(container, "dashboard");
  const [vaultsRes, txsRes, reconRes] = await Promise.all([
    api.get("/admin/vaults?limit=50"),
    api.get("/admin/transactions?limit=50"),
    api.get("/admin/reconciliation/runs"),
  ]);
  clear(container);

  const runReconBtn = el(
    "button",
    {
      type: "button",
      class: "btn btn-primary btn-sm",
      onclick: async () => {
        runReconBtn.disabled = true;
        try {
          const res = await api.post("/admin/reconciliation/run", {});
          showToast(`Reconciliation completed (${res.findings_count} findings).`, res.findings_count > 0 ? "warning" : "success");
          await render(container);
        } catch (err) {
          showToast(err.message || "Reconciliation trigger failed.", "danger");
        } finally {
          runReconBtn.disabled = false;
        }
      },
    },
    "Run Reconciliation"
  );

  container.appendChild(
    el("div", { class: "card" }, [
      el("div", { class: "card-header" }, [
        el("h2", { class: "section-title", text: "Reconciliation Runs & Findings" }),
        runReconBtn,
      ]),
      el("div", { class: "card-body" }, [
        (reconRes.findings || []).length === 0
          ? el("p", { class: "text-sm text-success", text: "No open reconciliation discrepancies." })
          : el(
              "div",
              { style: "display:flex;flex-direction:column;gap:8px;margin-bottom:14px;" },
              reconRes.findings.map((f) =>
                el("div", { class: "banner banner-warning" }, [
                  el("span", { text: `[${f.severity.toUpperCase()}] ${f.finding_type}: ${f.description}` }),
                ])
              )
            ),
        el("div", { class: "table-wrap" }, [
          el("table", { class: "data-table" }, [
            el("thead", {}, el("tr", {}, [
              el("th", { text: "App ID" }),
              el("th", { text: "Checked Vaults" }),
              el("th", { text: "On-Chain Escrow" }),
              el("th", { text: "Projected" }),
              el("th", { text: "Findings" }),
              el("th", { text: "Started" }),
            ])),
            el(
              "tbody",
              {},
              (reconRes.runs || []).map((r) =>
                el("tr", {}, [
                  el("td", { class: "font-mono", text: String(r.app_id) }),
                  el("td", { class: "tabular", text: String(r.checked_vaults) }),
                  el("td", { class: "tabular", text: fmtAlgo(r.onchain_escrow_microalgo) }),
                  el("td", { class: "tabular", text: fmtAlgo(r.projected_escrow_microalgo) }),
                  el("td", { class: "tabular", text: String(r.findings_count) }),
                  el("td", { class: "text-xs text-muted", text: fmtDateTime(r.started_at) }),
                ])
              )
            ),
          ]),
        ]),
      ]),
    ])
  );

  container.appendChild(
    el("div", { class: "grid-2" }, [
      el("div", { class: "card" }, [
        el("div", { class: "card-header" }, el("h3", { class: "section-title", text: "Vault Registry (Read-Only)" })),
        el("div", { class: "table-wrap" }, [
          el("table", { class: "data-table" }, [
            el("thead", {}, el("tr", {}, [el("th", { text: "Code" }), el("th", { text: "Deposited" }), el("th", { text: "Status" })])),
            el("tbody", {}, (vaultsRes.items || []).map((v) =>
              el("tr", {}, [
                el("td", { class: "font-mono text-xs", text: v.vault_code }),
                el("td", { class: "tabular", text: fmtAlgo(v.deposited_microalgo) }),
                el("td", {}, el("span", { class: "badge badge-neutral", text: v.legacy_unverified ? "legacy_unverified" : v.status })),
              ])
            )),
          ]),
        ]),
      ]),
      el("div", { class: "card" }, [
        el("div", { class: "card-header" }, el("h3", { class: "section-title", text: "Recent Transactions" })),
        el("div", { class: "table-wrap" }, [
          el("table", { class: "data-table" }, [
            el("thead", {}, el("tr", {}, [el("th", { text: "Type" }), el("th", { text: "Amount" }), el("th", { text: "Status" })])),
            el("tbody", {}, (txsRes.items || []).map((t) =>
              el("tr", {}, [
                el("td", { text: t.tx_type }),
                el("td", { class: "tabular", text: fmtAlgo(t.amount_microalgo) }),
                el("td", {}, el("span", { class: `badge ${t.status === "confirmed" ? "badge-success" : "badge-warning"}`, text: t.status })),
              ])
            )),
          ]),
        ]),
      ]),
    ])
  );
}
