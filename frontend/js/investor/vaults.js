/**
 * Investor My Vaults Page — Atomic Deposits & Condition-Verified Withdrawals.
 */
import { api } from "../api/client.js";
import { store } from "../store/store.js";
import { clear, el, fmtAlgo, fmtDate, fmtInr, renderPageSkeleton, showModal, showToast } from "../utils/dom.js";
import { signAndSendIntentTxns } from "../wallet/pera.js";

export async function render(container, { navigate }) {
  renderPageSkeleton(container, "cards");
  const res = await api.get("/vaults");
  clear(container);
  const vaults = res.items || [];
  const priceInr = store.state.priceQuote?.price_inr ? Number(store.state.priceQuote.price_inr) : null;

  const openDepositModal = (vault) => {
    const amtInput = el("input", { type: "number", step: "0.000001", min: "0.001", class: "form-input", placeholder: "1.5" });
    const statusText = el("div", { class: "text-xs text-muted" });
    showModal({
      title: `Deposit to ${vault.name}`,
      bodyNode: el("div", {}, [
        el("p", { class: "text-sm text-muted", style: "margin-bottom:12px;", text: `Wallet: ${vault.wallet_address}` }),
        el("div", { class: "form-field" }, [
          el("label", { class: "form-label", text: "Deposit Amount (ALGO)" }),
          amtInput,
          el("span", { class: "form-hint", text: "Estimated network fee: 0.002 ALGO (atomic group transaction)." }),
        ]),
        statusText,
      ]),
      actions: [
        { label: "Cancel", class: "btn btn-secondary", onClick: (close) => close() },
        {
          label: "Sign & Deposit",
          class: "btn btn-primary",
          onClick: async (close) => {
            const algoAmt = Number(amtInput.value);
            if (!algoAmt || algoAmt <= 0) {
              showToast("Enter a positive ALGO amount.", "warning");
              return;
            }
            const microalgo = Math.floor(algoAmt * 1_000_000);
            try {
              statusText.textContent = "Creating transaction intent...";
              const { intent } = await api.post(`/vaults/${vault.id}/intents/deposit`, {
                amount_microalgo: microalgo,
                idempotency_key: `dep-${vault.id}-${crypto.randomUUID()}`,
              });
              statusText.textContent = "Awaiting Pera Wallet signature...";
              const txId = await signAndSendIntentTxns(intent.unsigned_txns.txns_b64, vault.wallet_address);
              statusText.textContent = "Verifying transaction on Algorand...";
              const confirmed = await api.post("/transactions/confirm", { intent_id: intent.id, tx_id: txId });
              showToast(`Deposit ${confirmed.status}: ${txId.slice(0, 10)}...`, "success");
              close();
              await render(container, { navigate });
            } catch (err) {
              statusText.textContent = err.message || "Deposit cancelled or failed.";
              showToast(statusText.textContent, "danger");
            }
          },
        },
      ],
    });
  };

  const openWithdrawModal = (vault) => {
    const statusText = el("div", { class: "text-xs text-muted" });
    showModal({
      title: `Withdraw from ${vault.name}`,
      bodyNode: el("div", {}, [
        el("p", { class: "text-sm", style: "margin-bottom:8px;", text: `Principal: ${fmtAlgo(vault.deposited_microalgo)}` }),
        el("p", { class: "text-sm text-muted", style: "margin-bottom:8px;", text: `Refundable Storage Reserve: ${fmtAlgo(vault.mbr_reserved_microalgo)}` }),
        el("p", { class: "text-sm text-muted", style: "margin-bottom:12px;", text: `Receiving Wallet: ${vault.wallet_address}` }),
        statusText,
      ]),
      actions: [
        { label: "Cancel", class: "btn btn-secondary", onClick: (close) => close() },
        {
          label: "Confirm Withdrawal",
          class: "btn btn-primary",
          onClick: async (close) => {
            try {
              statusText.textContent = "Preparing withdrawal intent...";
              const { intent } = await api.post(`/vaults/${vault.id}/intents/withdraw`, {
                idempotency_key: `wd-${vault.id}-${crypto.randomUUID()}`,
              });
              statusText.textContent = "Awaiting Pera Wallet signature...";
              const txId = await signAndSendIntentTxns(intent.unsigned_txns.txns_b64, vault.wallet_address);
              const confirmed = await api.post("/transactions/confirm", { intent_id: intent.id, tx_id: txId });
              showToast(`Withdrawal ${confirmed.status}`, "success");
              close();
              await render(container, { navigate });
            } catch (err) {
              statusText.textContent = err.message || "Withdrawal failed.";
              showToast(statusText.textContent, "danger");
            }
          },
        },
      ],
    });
  };

  container.appendChild(
    el("div", { style: "display:flex;justify-content:space-between;align-items:center;" }, [
      el("div", {}, [
        el("h2", { class: "page-title", text: "My Savings Vaults" }),
        el("p", { class: "page-subtitle", text: "Non-custodial Algorand Box Storage vaults. Funds unlock only when target or deadline is reached." }),
      ]),
      el("button", { type: "button", class: "btn btn-primary", onclick: () => navigate("/investor/create-vault") }, "Create Vault"),
    ])
  );

  if (vaults.length === 0) {
    container.appendChild(
      el("div", { class: "card card-body" }, el("p", { class: "text-muted", text: "No vaults created yet." }))
    );
    return;
  }

  const grid = el(
    "div",
    { class: "grid-2" },
    vaults.map((v) => {
      const pct = Math.min(100, Math.round((v.deposited_microalgo / v.target_microalgo) * 100));
      const canDeposit = !v.legacy_unverified && v.status !== "withdrawn" && v.status !== "creation_pending";
      return el("div", { class: "card card-body" }, [
        el("div", { style: "display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;" }, [
          el("div", {}, [
            el("div", { class: "section-title", text: v.name }),
            el("div", { class: "text-xs text-faint font-mono", text: `${v.vault_code} · App #${v.app_id}` }),
          ]),
          el("span", {
            class: `badge ${v.legacy_unverified ? "badge-warning" : v.status === "withdrawn" ? "badge-neutral" : "badge-info"}`,
            text: v.legacy_unverified ? "Legacy Unverified" : v.status.replaceAll("_", " "),
          }),
        ]),
        el("div", { class: "progress-track" }, el("div", { class: `progress-fill ${pct >= 100 ? "is-complete" : ""}`, style: `width:${pct}%` })),
        el("div", { style: "display:flex;justify-content:space-between;margin:8px 0 12px;", class: "text-sm tabular" }, [
          el("strong", { text: `${fmtAlgo(v.deposited_microalgo)} / ${fmtAlgo(v.target_microalgo)}` }),
          el("span", { class: "text-muted", text: fmtInr(v.deposited_microalgo, priceInr) }),
        ]),
        el("div", { class: "text-xs text-muted", style: "margin-bottom:14px;", text: `Unlock Deadline: ${fmtDate(v.deadline_at)}` }),
        el("div", { style: "display:flex;gap:10px;" }, [
          el("button", { type: "button", class: "btn btn-primary btn-sm", disabled: !canDeposit, onclick: () => openDepositModal(v) }, "Deposit"),
          el("button", { type: "button", class: "btn btn-secondary btn-sm", disabled: !v.eligible_for_withdrawal, onclick: () => openWithdrawModal(v) }, "Withdraw"),
        ]),
      ]);
    })
  );
  container.appendChild(grid);
}
