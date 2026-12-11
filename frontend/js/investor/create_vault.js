/**
 * Create Savings Vault Page with Full On-Chain Disclosure.
 */
import { api } from "../api/client.js";
import { store } from "../store/store.js";
import { clear, el, renderPageSkeleton, showToast } from "../utils/dom.js";
import { signAndSendIntentTxns } from "../wallet/pera.js";

export async function render(container, { navigate }) {
  renderPageSkeleton(container, "form");
  const walletsRes = await api.get("/wallets");
  clear(container);
  const wallets = (walletsRes.items || []).filter((w) => w.status === "verified");
  const priceInr = store.state.priceQuote?.price_inr ? Number(store.state.priceQuote.price_inr) : null;

  if (wallets.length === 0) {
    container.appendChild(
      el("div", { class: "card card-body" }, [
        el("h3", { class: "section-title", text: "Verified Wallet Required" }),
        el("p", { class: "text-sm text-muted", style: "margin:10px 0 16px;", text: "Link and cryptographically verify your Algorand Pera Wallet before creating an on-chain vault." }),
        el("button", { type: "button", class: "btn btn-primary", onclick: () => navigate("/investor/wallet") }, "Go to Wallet Verification"),
      ])
    );
    return;
  }

  const walletSelect = el(
    "select",
    { class: "form-select" },
    wallets.map((w) => el("option", { value: w.address, text: `${w.address.slice(0, 10)}...${w.address.slice(-6)} (${w.network})` }))
  );
  const nameInput = el("input", { type: "text", class: "form-input", placeholder: "Emergency Reserve", required: true });
  const categorySelect = el(
    "select",
    { class: "form-select" },
    ["emergency", "travel", "hardware", "education", "investment", "general"].map((c) => el("option", { value: c, text: c.toUpperCase() }))
  );
  const currencySelect = el(
    "select",
    { class: "form-select" },
    [el("option", { value: "INR", text: "INR Target (Converted to ALGO)" }), el("option", { value: "ALGO", text: "Direct ALGO Target" })]
  );
  const amountInput = el("input", { type: "number", step: "0.01", min: "1", class: "form-input", placeholder: "5000", required: true });
  const algoPreview = el("div", { class: "form-hint tabular", text: "Target ALGO: —" });
  const deadlineInput = el("input", { type: "date", class: "form-input", required: true });
  const descInput = el("textarea", { class: "form-textarea", rows: "2", placeholder: "Optional goal notes..." });
  const submitBtn = el("button", { type: "submit", class: "btn btn-primary btn-lg" }, "Sign & Create On-Chain Vault");

  const updateAlgoPreview = () => {
    const val = Number(amountInput.value || 0);
    if (!val) {
      algoPreview.textContent = "Target ALGO: —";
      return;
    }
    if (currencySelect.value === "ALGO") {
      algoPreview.textContent = `Target ALGO: ${val.toFixed(6)} ALGO`;
    } else if (priceInr) {
      algoPreview.textContent = `Target ALGO: ${(val / priceInr).toFixed(6)} ALGO (at ₹${priceInr.toFixed(2)}/ALGO)`;
    } else {
      algoPreview.textContent = "Live INR quote unavailable — switch to Direct ALGO Target.";
    }
  };

  amountInput.addEventListener("input", updateAlgoPreview);
  currencySelect.addEventListener("change", updateAlgoPreview);

  const form = el(
    "form",
    {
      class: "card card-body",
      onsubmit: async (e) => {
        e.preventDefault();
        const val = Number(amountInput.value);
        let algoVal = val;
        let inrSnapshot = null;
        if (currencySelect.value === "INR") {
          if (!priceInr) {
            showToast("Live INR conversion unavailable. Switch to ALGO mode.", "warning");
            return;
          }
          inrSnapshot = val.toFixed(2);
          algoVal = val / priceInr;
        }
        const microalgo = Math.floor(algoVal * 1_000_000);
        if (microalgo <= 0) {
          showToast("Target amount must be positive.", "warning");
          return;
        }
        submitBtn.disabled = true;
        submitBtn.textContent = "Awaiting Wallet Signature...";
        try {
          const res = await api.post("/vaults/intents/create", {
            wallet_address: walletSelect.value,
            name: nameInput.value.trim(),
            category: categorySelect.value,
            icon_name: "vault",
            description: descInput.value.trim() || null,
            display_currency: currencySelect.value,
            target_microalgo: microalgo,
            target_inr_snapshot: inrSnapshot,
            deadline_at: new Date(`${deadlineInput.value}T23:59:59Z`).toISOString(),
            idempotency_key: `create-${crypto.randomUUID()}`,
          });
          const txId = await signAndSendIntentTxns(res.intent.unsigned_txns.txns_b64, walletSelect.value);
          await api.post("/transactions/confirm", { intent_id: res.intent.id, tx_id: txId });
          showToast("Vault submitted and verified!", "success");
          navigate("/investor/vaults");
        } catch (err) {
          showToast(err.message || "Vault creation cancelled or failed.", "danger");
        } finally {
          submitBtn.disabled = false;
          submitBtn.textContent = "Sign & Create On-Chain Vault";
        }
      },
    },
    [
      el("h2", { class: "page-title", style: "margin-bottom:16px;", text: "Create Non-Custodial Savings Vault" }),
      el("div", { class: "grid-2" }, [
        el("div", { class: "form-field" }, [el("label", { class: "form-label", text: "Verified Wallet" }), walletSelect]),
        el("div", { class: "form-field" }, [el("label", { class: "form-label", text: "Vault Title" }), nameInput]),
        el("div", { class: "form-field" }, [el("label", { class: "form-label", text: "Category" }), categorySelect]),
        el("div", { class: "form-field" }, [el("label", { class: "form-label", text: "Currency Mode" }), currencySelect]),
        el("div", { class: "form-field" }, [el("label", { class: "form-label", text: "Target Amount" }), amountInput, algoPreview]),
        el("div", { class: "form-field" }, [el("label", { class: "form-label", text: "Unlock Deadline (UTC)" }), deadlineInput]),
      ]),
      el("div", { class: "form-field" }, [el("label", { class: "form-label", text: "Description (Optional)" }), descInput]),
      el("div", { class: "banner banner-info", style: "margin-bottom:16px;" }, [
        el("span", {
          text: `On-Chain Rules: Locked until Target ALGO OR Deadline is reached. Box Storage Reserve: 0.035 ALGO (refunded on withdrawal). Network Fee: 0.002 ALGO. Network: ${(store.state.publicConfig?.algorand_network || "testnet").toUpperCase()}.`,
        }),
      ]),
      submitBtn,
    ]
  );

  container.appendChild(form);
}
