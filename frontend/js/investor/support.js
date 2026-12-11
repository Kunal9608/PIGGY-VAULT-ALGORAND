/**
 * Help, Non-Custodial Disclosures, & Legacy Vault Migration Info.
 */
import { store } from "../store/store.js";
import { clear, el } from "../utils/dom.js";

export async function render(container) {
  clear(container);
  const cfg = store.state.publicConfig || {};
  container.appendChild(
    el("div", { class: "card card-body" }, [
      el("h2", { class: "page-title", style: "margin-bottom:10px;", text: "Non-Custodial Architecture & Support" }),
      el("p", { class: "text-sm text-muted", style: "margin-bottom:12px;", text: "PIGGY VAULT never holds your private keys or recovery phrases. Administrators cannot withdraw, unlock, or alter your on-chain savings." }),
      el("ul", { style: "padding-left:18px;display:flex;flex-direction:column;gap:8px;", class: "text-sm" }, [
        el("li", { text: `Active Network: ${(cfg.algorand_network || "testnet").toUpperCase()}` }),
        el("li", { text: `Legacy Application ID (Preserved Read-Only): ${cfg.algorand_legacy_app_id || 757858796}` }),
        el("li", { text: `V2 Application ID: ${cfg.algorand_v2_app_id || "Pending V2 contract deployment"}` }),
        el("li", { text: "Unlock Invariant: Funds release only when deposited ALGO >= target ALGO OR chain timestamp >= deadline." }),
      ]),
    ])
  );
}
