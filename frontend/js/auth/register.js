/**
 * Centered Enterprise Investor Self-Registration with Clickable Terms & Privacy Modals.
 */
import { api } from "../api/client.js";
import { resolveEffectiveTheme, toggleTheme } from "../core/theme.js";
import { startRealtime } from "../realtime/sse.js";
import { store } from "../store/store.js";
import { clear, el, setInlineAlert, showModal, showToast } from "../utils/dom.js";
import { icon } from "../utils/icons.js";
import { createOtpWidget } from "./otp_widget.js";
import { buildAuthShowcase } from "./auth_showcase.js";

function openTermsModal() {
  showModal({
    title: "Terms of Service — PIGGY VAULT V2.0",
    bodyNode: el("div", { class: "legal-doc" }, [
      el("div", {}, [
        el("h4", {}, "1. Non-Custodial Platform Architecture"),
        el("p", {}, "PIGGY VAULT is a non-custodial savings interface powered by Algorand smart contracts. You retain sole control over your connected Algorand wallet and private keys at all times. Platform administrators cannot access, freeze, redirect, or withdraw your on-chain funds."),
      ]),
      el("div", {}, [
        el("h4", {}, "2. Smart Contract Vault Locking Rules"),
        el("ul", {}, [
          el("li", {}, "Funds deposited into a vault are locked on-chain inside isolated Algorand Box Storage."),
          el("li", {}, "Withdrawals are permitted by the smart contract only when your deposited ALGO balance meets or exceeds your target ALGO amount, OR when the on-chain deadline timestamp has been reached."),
          el("li", {}, "Vault creation requires a refundable 0.035 ALGO Minimum Balance Requirement (MBR) storage reserve, returned automatically upon vault withdrawal."),
        ]),
      ]),
      el("div", {}, [
        el("h4", {}, "3. Market Quotes & Settlement Currency"),
        el("p", {}, "Live INR conversions are indicative market quotes sourced from CoinGecko. All on-chain deposits, balances, and withdrawals settle strictly in ALGO (microALGO)."),
      ]),
      el("div", {}, [
        el("h4", {}, "4. Account Access & Security"),
        el("p", {}, "Accounts use passwordless email OTP authentication and single-device session enforcement. Signing in on a new browser automatically terminates any previous active session."),
      ]),
    ]),
    actions: [{ label: "I Understand", class: "btn btn-primary", onClick: (close) => close() }],
  });
}

function openPrivacyModal() {
  showModal({
    title: "Privacy Policy — PIGGY VAULT V2.0",
    bodyNode: el("div", { class: "legal-doc" }, [
      el("div", {}, [
        el("h4", {}, "1. Information We Collect & Encrypt"),
        el("ul", {}, [
          el("li", {}, "Account Identity: Full name, username, and verified email address."),
          el("li", {}, "Field-Level Encryption: Email addresses and full names are encrypted at rest using AES-256-GCM with versioned keys and searched via keyed HMAC-SHA256 blind indexes."),
          el("li", {}, "Zero Secret Storage: We never collect, request, or store passwords, wallet private keys, or 25-word recovery phrases."),
        ]),
      ]),
      el("div", {}, [
        el("h4", {}, "2. Public Blockchain Data"),
        el("p", {}, "Algorand wallet addresses, smart contract box states, and confirmed transaction IDs are inherently public on the Algorand ledger."),
      ]),
      el("div", {}, [
        el("h4", {}, "3. Transactional Communications"),
        el("p", {}, "We send essential security and financial emails (OTP verification, new device sign-in alerts, deposit/withdrawal confirmations, and deadline reminders) via Brevo Transactional Email."),
      ]),
      el("div", {}, [
        el("h4", {}, "4. Auditability & Data Retention"),
        el("p", {}, "Security and financial audit logs are retained with tamper-evident HMAC integrity digests to protect account integrity and reconcile on-chain projections."),
      ]),
    ]),
    actions: [{ label: "Close", class: "btn btn-primary", onClick: (close) => close() }],
  });
}

export async function render(root, { navigate }) {
  clear(root);
  const bodySlot = el("div");
  const cardTitle = el("h1", { class: "page-title", text: "Create account" });
  const cardSubtitle = el("p", { class: "page-subtitle", text: "Start saving in non-custodial Algorand vaults." });

  let activeWidget = null;
  let challengeId = null;
  let registeredEmail = "";

  const themeBtn = el(
    "button",
    {
      type: "button",
      class: "btn btn-ghost btn-sm",
      "aria-label": "Toggle color theme",
      onclick: () => {
        const mode = toggleTheme();
        clear(themeBtn);
        themeBtn.appendChild(icon(mode === "dark" ? "sun" : "moon", 16));
      },
    },
    [icon(resolveEffectiveTheme() === "dark" ? "sun" : "moon", 16)]
  );

  const renderForm = () => {
    clear(bodySlot);
    cardTitle.textContent = "Create account";
    cardSubtitle.textContent = "Start saving in non-custodial Algorand vaults.";

    const alertSlot = el("div", { class: "hidden" });
    const fullName = el("input", { id: "reg-name", type: "text", class: "form-input", required: true, placeholder: "Aarav Sharma" });
    const username = el("input", { id: "reg-username", type: "text", class: "form-input", required: true, placeholder: "aarav_s" });
    const email = el("input", { id: "reg-email", type: "email", class: "form-input", required: true, placeholder: "aarav@example.com" });
    const termsChk = el("input", { id: "reg-terms", type: "checkbox", class: "form-checkbox", required: true });
    const privacyChk = el("input", { id: "reg-privacy", type: "checkbox", class: "form-checkbox", required: true });
    const submitBtn = el("button", { type: "submit", class: "btn btn-primary btn-lg btn-block" }, "Create Account & Verify Email");

    const form = el(
      "form",
      {
        novalidate: true,
        onsubmit: async (e) => {
          e.preventDefault();
          setInlineAlert(alertSlot, "");

          const nameVal = fullName.value.trim();
          const userVal = username.value.trim();
          const emailVal = email.value.trim();

          if (nameVal.length < 2 || userVal.length < 3 || !emailVal.includes("@")) {
            const msg = "Please enter your full name, a valid username (3+ chars), and email address.";
            setInlineAlert(alertSlot, msg, "warning");
            showToast("Check your details", "warning", msg);
            return;
          }
          if (!termsChk.checked || !privacyChk.checked) {
            const msg = "Please accept both the Terms of Service and Privacy Policy to continue.";
            setInlineAlert(alertSlot, msg, "warning");
            showToast("Consent required", "warning", msg);
            return;
          }

          submitBtn.disabled = true;
          submitBtn.textContent = "Creating Account...";
          try {
            const res = await api.post(
              "/auth/register",
              {
                full_name: nameVal,
                username: userVal,
                email: emailVal,
                terms_accepted: termsChk.checked,
                privacy_accepted: privacyChk.checked,
              },
              { skipAuthRedirect: true }
            );
            challengeId = res.challenge_id;
            registeredEmail = emailVal;
            showToast("Verification code sent", "success", `Enter the 8-character code sent to ${emailVal}.`);
            renderVerify(res);
          } catch (err) {
            const msg = err.message || "Registration failed.";
            setInlineAlert(alertSlot, msg, "danger");
            showToast("Registration failed", "danger", msg);
          } finally {
            submitBtn.disabled = false;
            submitBtn.textContent = "Create Account & Verify Email";
          }
        },
      },
      [
        alertSlot,
        el("div", { class: "form-field" }, [el("label", { class: "form-label", for: "reg-name", text: "Full Name" }), fullName]),
        el("div", { class: "form-field" }, [el("label", { class: "form-label", for: "reg-username", text: "Username" }), username]),
        el("div", { class: "form-field" }, [el("label", { class: "form-label", for: "reg-email", text: "Email Address" }), email]),
        el("div", { class: "checkbox-row" }, [
          termsChk,
          el("span", {}, [
            "I accept the ",
            el("button", { type: "button", class: "terms-inline-link", onclick: openTermsModal }, "Terms of Service"),
          ]),
        ]),
        el("div", { class: "checkbox-row", style: "margin-bottom:18px;" }, [
          privacyChk,
          el("span", {}, [
            "I accept the ",
            el("button", { type: "button", class: "terms-inline-link", onclick: openPrivacyModal }, "Privacy Policy"),
          ]),
        ]),
        submitBtn,
        el("div", { style: "text-align:center;margin-top:18px;padding-top:14px;border-top:1px solid var(--border);", class: "text-sm text-muted" }, [
          "Already have an account? ",
          el("button", { type: "button", class: "terms-inline-link", onclick: () => navigate("/login") }, "Sign In"),
        ]),
      ]
    );
    bodySlot.appendChild(form);
  };

  const renderVerify = (meta) => {
    clear(bodySlot);
    cardTitle.textContent = "Verify your email";
    cardSubtitle.textContent = `Code sent to ${registeredEmail}`;
    activeWidget = createOtpWidget({
      expirySeconds: meta.expires_in_seconds || 300,
      resendCooldownSeconds: meta.resend_cooldown_seconds || 60,
      onResend: async () => {
        const res = await api.post("/auth/otp/request", { identifier: registeredEmail, purpose: "register" }, { skipAuthRedirect: true });
        challengeId = res.challenge_id || challengeId;
      },
      onSubmit: async (code) => {
        const res = await api.post(
          "/auth/otp/verify",
          { challenge_id: challengeId, otp_code: code, purpose: "register" },
          { skipAuthRedirect: true }
        );
        activeWidget?.destroy();
        store.setState({ user: res.user, csrfToken: res.csrf_token });
        startRealtime();
        showToast("Account activated", "success", "Welcome to PIGGY VAULT.");
        await navigate(res.redirect_to || "/investor/overview", { replace: true });
      },
    });
    bodySlot.appendChild(activeWidget.node);
  };

  const card = el("div", { class: "auth-card page-enter" }, [
    el("div", { class: "auth-mobile-brand" }, [
      el("img", { src: "/assets/brand/logo.svg", alt: "PIGGY VAULT", width: 32, height: 32 }),
      el("span", { class: "font-display", style: "font-weight:700;font-size:16px;", text: "PIGGY VAULT" }),
    ]),
    el("div", { class: "auth-card-header" }, [cardTitle, cardSubtitle]),
    bodySlot,
  ]);

  const rightPanel = el("section", { class: "auth-panel" }, [
    el("div", { class: "auth-topbar-actions" }, themeBtn),
    card,
  ]);

  root.appendChild(el("main", { class: "auth-split" }, [buildAuthShowcase(), rightPanel]));
  renderForm();
}
