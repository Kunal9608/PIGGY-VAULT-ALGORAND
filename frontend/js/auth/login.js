/**
 * Centered Enterprise Login Page (Unified Admin & Investor Passwordless Auth).
 */
import { api } from "../api/client.js";
import { resolveEffectiveTheme, toggleTheme } from "../core/theme.js";
import { startRealtime } from "../realtime/sse.js";
import { store } from "../store/store.js";
import { clear, el, setInlineAlert, showToast } from "../utils/dom.js";
import { icon } from "../utils/icons.js";
import { createOtpWidget } from "./otp_widget.js";
import { buildAuthShowcase } from "./auth_showcase.js";

export async function render(root, { navigate }) {
  clear(root);
  let activeWidget = null;
  let currentIdentifier = "";
  let currentChallengeId = null;

  const bodySlot = el("div");
  const cardTitle = el("h1", { class: "page-title", text: "Access Your Vault" });
  const cardSubtitle = el("p", { class: "page-subtitle", text: "Sign in with your username or email to manage your savings." });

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

  const renderIdentifierStep = () => {
    activeWidget?.destroy();
    clear(bodySlot);
    cardTitle.textContent = "Access Your Vault";
    cardSubtitle.textContent = "Sign in with your username or email to manage your savings.";

    const alertSlot = el("div", { class: "hidden" });
    const idInput = el("input", {
      id: "login-identifier",
      type: "text",
      class: "form-input",
      placeholder: "username or you@domain.com",
      autocomplete: "username",
      required: true,
    });
    const submitBtn = el("button", { type: "submit", class: "btn btn-primary btn-lg btn-block" }, "Continue with Email Code");

    const form = el(
      "form",
      {
        novalidate: true,
        onsubmit: async (e) => {
          e.preventDefault();
          setInlineAlert(alertSlot, "");
          const val = idInput.value.trim();
          if (!val || val.length < 3) {
            const msg = "Please enter a valid username or email address.";
            setInlineAlert(alertSlot, msg, "warning");
            showToast("Missing identifier", "warning", msg);
            idInput.focus();
            return;
          }
          submitBtn.disabled = true;
          submitBtn.textContent = "Sending Code...";
          try {
            const res = await api.post(
              "/auth/otp/request",
              { identifier: val, purpose: "login" },
              { skipAuthRedirect: true }
            );
            currentIdentifier = val;
            currentChallengeId = res.challenge_id || null;
            showToast("Verification requested", "success", "Check your registered email for the 8-character code.");
            renderOtpStep(res);
          } catch (err) {
            const msg = err.message || "Unable to send verification code.";
            setInlineAlert(alertSlot, msg, "danger");
            showToast("Request failed", "danger", msg);
          } finally {
            submitBtn.disabled = false;
            submitBtn.textContent = "Continue with Email Code";
          }
        },
      },
      [
        alertSlot,
        el("div", { class: "form-field" }, [
          el("label", { class: "form-label", for: "login-identifier", text: "Username or Email" }),
          el("div", { class: "input-with-icon" }, [
            el("span", { class: "input-icon-lead", "aria-hidden": "true" }, icon("mail", 16)),
            idInput,
          ]),
        ]),
        submitBtn,
        el("div", { style: "text-align:center;margin-top:20px;padding-top:16px;border-top:1px solid var(--border);", class: "text-sm text-muted" }, [
          "New to PIGGY VAULT? ",
          el(
            "button",
            {
              type: "button",
              class: "terms-inline-link",
              onclick: () => navigate("/register"),
            },
            "Create Investor Account"
          ),
        ]),
      ]
    );
    bodySlot.appendChild(form);
    setTimeout(() => idInput.focus(), 50);
  };

  const renderOtpStep = (otpMeta) => {
    clear(bodySlot);
    cardTitle.textContent = "Verify your identity";
    cardSubtitle.textContent = `Code sent to ${currentIdentifier}`;

    activeWidget = createOtpWidget({
      expirySeconds: otpMeta.expires_in_seconds || 300,
      resendCooldownSeconds: otpMeta.resend_cooldown_seconds || 60,
      onResend: async () => {
        const res = await api.post(
          "/auth/otp/request",
          { identifier: currentIdentifier, purpose: "login" },
          { skipAuthRedirect: true }
        );
        currentChallengeId = res.challenge_id || currentChallengeId;
      },
      onSubmit: async (code) => {
        const res = await api.post(
          "/auth/otp/verify",
          {
            identifier: currentIdentifier,
            challenge_id: currentChallengeId,
            otp_code: code,
            purpose: "login",
          },
          { skipAuthRedirect: true }
        );
        activeWidget?.destroy();
        store.setState({ user: res.user, csrfToken: res.csrf_token });
        startRealtime();
        showToast(`Welcome back, ${res.user.username}`, "success", "Signed in securely.");
        await navigate(res.redirect_to || "/investor/overview", { replace: true });
      },
    });

    bodySlot.appendChild(
      el("div", { style: "margin-bottom:10px;display:flex;justify-content:flex-end;" }, [
        el(
          "button",
          { type: "button", class: "btn btn-ghost btn-sm", onclick: renderIdentifierStep },
          "Use different account"
        ),
      ])
    );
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
  renderIdentifierStep();
}
