/**
 * Shared Investment & Savings Showcase Panel for Auth Pages.
 */
import { store } from "../store/store.js";
import { el } from "../utils/dom.js";
import { icon } from "../utils/icons.js";

function pillar(iconName, title, desc) {
  return el("div", { class: "auth-pillar-item" }, [
    el("span", { class: "auth-pillar-icon" }, icon(iconName, 16)),
    el("div", {}, [
      el("div", { class: "text-sm", style: "font-weight:600;color:var(--ink);", text: title }),
      el("div", { class: "text-xs text-muted", text: desc }),
    ]),
  ]);
}

export function buildAuthShowcase() {
  const quote = store.state.priceQuote;
  const priceText = quote?.price_inr ? `₹${Number(quote.price_inr).toFixed(2)} / ALGO` : "Algorand Testnet";

  const previewCard = el("div", { class: "auth-vault-preview" }, [
    el("div", { class: "auth-vault-preview-top" }, [
      el("div", {}, [
        el("div", { class: "text-xs text-faint", style: "text-transform:uppercase;letter-spacing:0.05em;", text: "Sample Goal Vault" }),
        el("div", { class: "font-display", style: "font-size:16px;font-weight:700;color:var(--ink);margin-top:2px;", text: "Emergency Reserve · 2026" }),
      ]),
      el("span", { class: "badge badge-success", text: "78% Funded" }),
    ]),
    el("div", { class: "progress-track" }, el("div", { class: "progress-fill", style: "width:78%;" })),
    el("div", { class: "auth-vault-metrics" }, [
      el("div", {}, [
        el("div", { class: "auth-metric-label", text: "Locked Saved" }),
        el("div", { class: "auth-metric-val", text: "1,560 ALGO" }),
      ]),
      el("div", {}, [
        el("div", { class: "auth-metric-label", text: "Goal Target" }),
        el("div", { class: "auth-metric-val", text: "2,000 ALGO" }),
      ]),
      el("div", {}, [
        el("div", { class: "auth-metric-label", text: "Custody Risk" }),
        el("div", { class: "auth-metric-val", style: "color:var(--primary-accent);", text: "0% (On-Chain)" }),
      ]),
    ]),
  ]);

  return el("aside", { class: "auth-showcase", "aria-label": "Platform overview" }, [
    el("div", { class: "auth-showcase-brand" }, [
      el("div", { class: "auth-brand-row" }, [
        el("img", { src: "/assets/brand/logo.svg", alt: "PIGGY VAULT", width: 34, height: 34 }),
        el("div", {}, [
          el("div", { class: "font-display", style: "font-weight:700;font-size:16px;letter-spacing:-0.01em;", text: "PIGGY VAULT" }),
          el("div", { class: "text-xs text-faint", text: "Non-Custodial Savings Protocol" }),
        ]),
      ]),
      el("span", { class: "auth-protocol-pill" }, [icon("activity", 12), priceText]),
    ]),

    el("div", { class: "auth-hero-copy" }, [
      el("h2", { class: "auth-hero-title", text: "Goal-locked savings, verified on-chain." }),
      el("p", {
        class: "auth-hero-sub",
        text: "Build disciplined ALGO savings vaults with smart-contract lock rules. Withdrawals unlock automatically only when your target or deadline is reached.",
      }),
      previewCard,
      el("div", { class: "auth-pillars" }, [
        pillar("shield", "100% Non-Custodial Control", "Your Pera Wallet signs every deposit and withdrawal; admins never hold keys."),
        pillar("lock", "Smart-Contract Discipline", "Funds stay isolated in Algorand Box Storage until your goal condition clears."),
        pillar("check", "Passwordless 8-Char OTP", "Single-device session enforcement with encrypted audit logs."),
      ]),
    ]),

    el("div", { class: "text-xs text-faint", text: "PIGGY VAULT V2.0 · Algorand Smart Contract Savings" }),
  ]);
}
