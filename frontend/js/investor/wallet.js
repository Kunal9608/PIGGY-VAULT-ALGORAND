/**
 * Algorand Pera Wallet Management & Ownership Challenge Verification.
 */
import { api } from "../api/client.js";
import { store } from "../store/store.js";
import { clear, el, fmtAlgo, renderPageSkeleton, showToast } from "../utils/dom.js";
import { connectPeraWallet, disconnectPeraWallet, signOwnershipChallenge } from "../wallet/pera.js";

export async function render(container) {
  renderPageSkeleton(container, "cards");
  const res = await api.get("/wallets");
  clear(container);
  const wallets = res.items || [];

  const connectBtn = el(
    "button",
    {
      type: "button",
      class: "btn btn-primary",
      onclick: async () => {
        connectBtn.disabled = true;
        connectBtn.textContent = "Connecting Pera Wallet...";
        try {
          const addr = await connectPeraWallet();
          showToast(`Connected ${addr.slice(0, 8)}... Now sign ownership challenge.`, "info");
          const ch = await api.post("/wallets/challenge", { wallet_address: addr, intended_action: "link_wallet" });
          const sigB64 = await signOwnershipChallenge(addr, ch.message);
          await api.post("/wallets/verify", { challenge_id: ch.challenge_id, signature_b64: sigB64, provider: "pera" });
          showToast("Wallet cryptographically verified and linked!", "success");
          await render(container);
        } catch (err) {
          showToast(err.message || "Wallet verification failed or cancelled.", "danger");
        } finally {
          connectBtn.disabled = false;
          connectBtn.textContent = "Connect & Verify Pera Wallet";
        }
      },
    },
    "Connect & Verify Pera Wallet"
  );

  container.appendChild(
    el("div", { class: "card card-body" }, [
      el("div", { style: "display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;" }, [
        el("div", {}, [
          el("h2", { class: "section-title", text: "Non-Custodial Wallet Connections" }),
          el("p", { class: "text-sm text-muted", text: "Email login and wallet signing are independent security boundaries. PIGGY VAULT never stores private keys or recovery phrases." }),
        ]),
        el("div", { style: "display:flex;gap:10px;" }, [
          connectBtn,
          store.state.peraConnectedAddress
            ? el("button", { type: "button", class: "btn btn-secondary", onclick: async () => { await disconnectPeraWallet(); await render(container); } }, "Disconnect Session")
            : null,
        ]),
      ]),
    ])
  );

  container.appendChild(
    el("div", { class: "card" }, [
      el("div", { class: "card-header" }, el("h3", { class: "section-title", text: "Verified Linked Wallets" })),
      el(
        "div",
        { class: "card-body" },
        wallets.length === 0
          ? el("p", { class: "text-sm text-muted", text: "No verified wallets linked to this account yet." })
          : el(
              "div",
              { style: "display:flex;flex-direction:column;gap:12px;" },
              wallets.map((w) =>
                el("div", { style: "display:flex;justify-content:space-between;align-items:center;padding:12px;border:1px solid var(--border);border-radius:8px;flex-wrap:wrap;gap:10px;" }, [
                  el("div", {}, [
                    el("div", { class: "font-mono text-sm", text: w.address }),
                    el("div", { class: "text-xs text-muted", text: `${w.provider.toUpperCase()} · ${w.network} · Balance: ${fmtAlgo(w.balance_microalgo)}` }),
                  ]),
                  el("div", { style: "display:flex;gap:8px;align-items:center;" }, [
                    el("span", { class: "badge badge-success", text: w.status }),
                    el(
                      "button",
                      {
                        type: "button",
                        class: "btn btn-secondary btn-sm",
                        onclick: async () => {
                          try {
                            await api.post(`/wallets/${w.id}/unlink`, {});
                            showToast("Wallet unlinked.", "info");
                            await render(container);
                          } catch (err) {
                            showToast(err.message || "Could not unlink wallet.", "warning");
                          }
                        },
                      },
                      "Unlink"
                    ),
                  ]),
                ])
              )
            )
      ),
    ])
  );
}
