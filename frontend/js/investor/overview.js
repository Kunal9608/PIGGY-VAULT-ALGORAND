/**
 * Investor Overview Dashboard — Real Backend & On-Chain Data Only.
 */
import { api } from "../api/client.js";
import { store } from "../store/store.js";
import { clear, el, fmtAlgo, fmtDate, fmtInr, renderPageSkeleton } from "../utils/dom.js";
import { icon } from "../utils/icons.js";

export async function render(container, { navigate }) {
  renderPageSkeleton(container, "dashboard");

  const [summary, vaultsRes, txRes, walletsRes, priceRes] = await Promise.all([
    api.get("/ledger/summary"),
    api.get("/vaults"),
    api.get("/transactions?limit=5"),
    api.get("/wallets"),
    api.get("/prices/algo-inr").catch(() => store.state.priceQuote),
  ]);

  if (priceRes) store.setState({ priceQuote: priceRes });
  const priceInr = priceRes?.price_inr ? Number(priceRes.price_inr) : null;
  const vaults = vaultsRes.items || [];
  const txs = txRes.items || [];
  const wallets = walletsRes.items || [];
  const primaryWallet = wallets.find((w) => w.is_primary) || wallets[0];
  const eligibleCount = vaults.filter((v) => v.eligible_for_withdrawal).length;

  clear(container);

  const welcome = el("section", { class: "savings-welcome" }, [
    el("div", {}, [
      el("div", { class: "savings-eyebrow", text: "YOUR SAVINGS WORKSPACE" }),
      el("h2", { text: "Make every goal count." }),
      el("p", { text: "Build your reserve, follow your progress and unlock savings when your on-chain conditions are met." }),
    ]),
    el("button", { class: "btn btn-primary", type: "button", onclick: () => navigate("/investor/create-vault") }, [icon("plus", 16), "Create a vault"]),
  ]);

  const kpis = el("div", { class: "kpi-grid" }, [
    el("div", { class: "kpi-card savings-total" }, [
      el("div", { class: "kpi-label", text: "Total Saved (ALGO)" }),
      el("div", { class: "kpi-value tabular", text: fmtAlgo(summary.total_saved_microalgo) }),
      el("div", { class: "kpi-sub tabular", text: `Est. ${fmtInr(summary.total_saved_microalgo, priceInr)}` }),
    ]),
    el("div", { class: "kpi-card" }, [
      el("div", { class: "kpi-label", text: "Active Vaults" }),
      el("div", { class: "kpi-value tabular", text: String(summary.active_vaults) }),
      el("div", { class: "kpi-sub", text: `${summary.completed_vaults} completed · ${eligibleCount} eligible to withdraw` }),
    ]),
    el("div", { class: "kpi-card" }, [
      el("div", { class: "kpi-label", text: "Wallet Balance" }),
      el("div", { class: "kpi-value tabular", text: primaryWallet ? fmtAlgo(primaryWallet.balance_microalgo) : "No Wallet" }),
      el("div", { class: "kpi-sub", text: primaryWallet ? `${primaryWallet.address.slice(0, 8)}... (${primaryWallet.network})` : "Link Pera Wallet to deposit" }),
    ]),
    el("div", { class: "kpi-card" }, [
      el("div", { class: "kpi-label", text: "Pending Transactions" }),
      el("div", { class: "kpi-value tabular", text: String(summary.pending_transactions) }),
      el("div", { class: "kpi-sub", text: `Network: ${(store.state.publicConfig?.algorand_network || "testnet").toUpperCase()}` }),
    ]),
  ]);

  const activeVaultsCard = el("div", { class: "card" }, [
    el("div", { class: "card-header" }, [
      el("h3", { class: "section-title", text: "Savings Goal Progress" }),
      el("button", { type: "button", class: "btn btn-primary btn-sm", onclick: () => navigate("/investor/create-vault") }, "New Vault"),
    ]),
    el(
      "div",
      { class: "card-body" },
      vaults.length === 0
        ? el("p", { class: "text-sm text-muted", text: "No savings vaults yet. Verify your wallet and create your first non-custodial vault." })
        : el(
            "div",
            { style: "display:flex;flex-direction:column;gap:14px;" },
            vaults.slice(0, 4).map((v) => {
              const pct = v.target_microalgo > 0 ? Math.max(0, Math.min(100, Math.round((v.deposited_microalgo / v.target_microalgo) * 100))) : 0;
              return el("div", { style: "padding:12px;border:1px solid var(--border);border-radius:8px;" }, [
                el("div", { style: "display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;" }, [
                  el("strong", { text: v.name }),
                  el("span", { class: `badge ${v.eligible_for_withdrawal ? "badge-success" : "badge-info"}`, text: v.status.replaceAll("_", " ") }),
                ]),
                el("div", { class: "progress-track" }, el("div", { class: `progress-fill ${pct >= 100 ? "is-complete" : ""}`, style: `width:${pct}%` })),
                el("div", { style: "display:flex;justify-content:space-between;margin-top:6px;", class: "text-xs text-muted tabular" }, [
                  el("span", { text: `${fmtAlgo(v.deposited_microalgo)} / ${fmtAlgo(v.target_microalgo)} (${pct}%)` }),
                  el("span", { text: `Deadline ${fmtDate(v.deadline_at)}` }),
                ]),
              ]);
            })
          )
    ),
  ]);

  const recentTxCard = el("div", { class: "card" }, [
    el("div", { class: "card-header" }, [
      el("h3", { class: "section-title", text: "Recent Blockchain Activity" }),
      el("button", { type: "button", class: "btn btn-ghost btn-sm", onclick: () => navigate("/investor/transactions") }, "View All"),
    ]),
    el(
      "div",
      { class: "card-body table-wrap" },
      txs.length === 0
        ? el("p", { class: "text-sm text-muted", text: "No confirmed or pending transactions yet." })
        : el("table", { class: "data-table" }, [
            el("thead", {}, el("tr", {}, [el("th", { text: "Type" }), el("th", { text: "Amount" }), el("th", { text: "Status" })])),
            el(
              "tbody",
              {},
              txs.map((t) =>
                el("tr", {}, [
                  el("td", { text: t.tx_type.replaceAll("_", " ") }),
                  el("td", { class: "tabular", text: fmtAlgo(t.amount_microalgo) }),
                  el("td", {}, el("span", { class: `badge ${t.status === "confirmed" ? "badge-success" : "badge-warning"}`, text: t.status })),
                ])
              )
            ),
          ])
    ),
  ]);

  container.appendChild(welcome);
  container.appendChild(kpis);
  container.appendChild(
    el("div", { class: "banner banner-info" }, [
      el("span", {
        text: priceRes?.disclaimer || "INR figures are indicative market quotes. Smart contract settlement occurs strictly in ALGO.",
      }),
    ])
  );
  container.appendChild(el("div", { class: "grid-2" }, [activeVaultsCard, recentTxCard]));
}
