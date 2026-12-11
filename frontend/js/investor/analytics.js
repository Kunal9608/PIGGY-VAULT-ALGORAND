/**
 * Investor Portfolio Analytics (Pure SVG Visualization from Real Backend Data).
 */
import { api } from "../api/client.js";
import { clear, el, fmtAlgo, renderPageSkeleton } from "../utils/dom.js";

export async function render(container) {
  renderPageSkeleton(container, "dashboard");
  const res = await api.get("/vaults");
  clear(container);
  const vaults = res.items || [];

  const byCategory = {};
  for (const v of vaults) {
    byCategory[v.category] = (byCategory[v.category] || 0) + Number(v.deposited_microalgo || 0);
  }
  const entries = Object.entries(byCategory);
  const total = entries.reduce((acc, [, val]) => acc + val, 0);

  const bars = entries.length === 0
    ? el("p", { class: "text-sm text-muted", text: "Create and fund vaults to view category distribution." })
    : el(
        "div",
        { style: "display:flex;flex-direction:column;gap:12px;" },
        entries.map(([cat, amt]) => {
          const pct = total > 0 ? Math.round((amt / total) * 100) : 0;
          return el("div", {}, [
            el("div", { style: "display:flex;justify-content:space-between;font-size:13px;margin-bottom:4px;" }, [
              el("strong", { text: cat.toUpperCase() }),
              el("span", { class: "tabular text-muted", text: `${fmtAlgo(amt)} (${pct}%)` }),
            ]),
            el("div", { class: "progress-track" }, el("div", { class: "progress-fill", style: `width:${pct}%` })),
          ]);
        })
      );

  container.appendChild(
    el("div", { class: "card card-body" }, [
      el("h2", { class: "page-title", style: "margin-bottom:6px;", text: "Portfolio Distribution" }),
      el("p", { class: "page-subtitle", style: "margin-bottom:18px;", text: "Real-time allocation across your verified Algorand savings vaults." }),
      bars,
    ])
  );
}
