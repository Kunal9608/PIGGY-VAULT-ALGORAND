/**
 * Investor Transactions History & CSV Export.
 */
import { api } from "../api/client.js";
import { clear, el, fmtAlgo, fmtDateTime, renderPageSkeleton } from "../utils/dom.js";

export async function render(container) {
  renderPageSkeleton(container, "list");
  const res = await api.get("/transactions?limit=100");
  clear(container);
  const allRows = res.items || [];

  const searchInput = el("input", { type: "search", class: "form-input", placeholder: "Search tx ID or wallet...", style: "max-width:280px;" });
  const tbody = el("tbody");

  const renderRows = (q = "") => {
    clear(tbody);
    const filtered = allRows.filter(
      (r) =>
        !q ||
        (r.tx_id || "").toLowerCase().includes(q) ||
        r.tx_type.toLowerCase().includes(q) ||
        r.wallet_address.toLowerCase().includes(q)
    );
    for (const r of filtered) {
      tbody.appendChild(
        el("tr", {}, [
          el("td", { text: r.tx_type.replaceAll("_", " ") }),
          el("td", { class: "font-mono text-xs", text: r.tx_id ? `${r.tx_id.slice(0, 14)}...` : "—" }),
          el("td", { class: "tabular", text: fmtAlgo(r.amount_microalgo) }),
          el("td", {}, el("span", { class: `badge ${r.status === "confirmed" ? "badge-success" : "badge-warning"}`, text: r.status })),
          el("td", { class: "tabular", text: r.confirmed_round ? String(r.confirmed_round) : "—" }),
          el("td", { class: "text-xs text-muted", text: fmtDateTime(r.created_at) }),
        ])
      );
    }
  };

  searchInput.addEventListener("input", () => renderRows(searchInput.value.trim().toLowerCase()));
  renderRows();

  container.appendChild(
    el("div", { class: "card" }, [
      el("div", { class: "card-header" }, [
        el("h2", { class: "section-title", text: "Transaction Ledger" }),
        el("div", { style: "display:flex;gap:10px;align-items:center;" }, [
          searchInput,
          el("a", { href: "/api/v1/transactions/export.csv", class: "btn btn-secondary btn-sm" }, "Export CSV"),
        ]),
      ]),
      el("div", { class: "table-wrap" }, [
        el("table", { class: "data-table" }, [
          el("thead", {}, el("tr", {}, [
            el("th", { text: "Type" }),
            el("th", { text: "Blockchain TxID" }),
            el("th", { text: "Amount" }),
            el("th", { text: "Status" }),
            el("th", { text: "Round" }),
            el("th", { text: "Timestamp" }),
          ])),
          tbody,
        ]),
      ]),
    ])
  );
}
