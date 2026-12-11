/**
 * Accessible 8-Character Uppercase Alphanumeric OTP Verification Widget.
 */
import { el, setInlineAlert, showToast } from "../utils/dom.js";

export function createOtpWidget({
  length = 8,
  expirySeconds = 300,
  resendCooldownSeconds = 60,
  onSubmit,
  onResend,
}) {
  const inputs = [];
  let expiryTimer = null;
  let resendTimer = null;
  let expLeft = expirySeconds;
  let resendLeft = resendCooldownSeconds;
  let expiresAt = 0;
  let resendAt = 0;

  const alertSlot = el("div", { class: "hidden" });
  const expiryLabel = el("span", { class: "text-xs text-muted tabular" });
  const resendBtn = el("button", { type: "button", class: "btn btn-ghost btn-sm", disabled: true });
  const verifyBtn = el("button", { type: "submit", class: "btn btn-primary btn-lg btn-block" }, "Verify & Continue");

  const getValue = () => inputs.map((i) => i.value.toUpperCase()).join("");

  const syncValueFromPaste = (raw) => {
    const cleaned = String(raw || "").replace(/[^a-zA-Z0-9]/g, "").toUpperCase().slice(0, length);
    for (let i = 0; i < length; i++) {
      inputs[i].value = cleaned[i] || "";
    }
    const focusIdx = Math.min(cleaned.length, length - 1);
    inputs[focusIdx]?.focus();
  };

  const grid = el("div", { class: "otp-grid", role: "group", "aria-label": "8-character verification code" });
  for (let i = 0; i < length; i++) {
    const cell = el("input", {
      type: "text",
      inputmode: "text",
      maxlength: "1",
      autocomplete: i === 0 ? "one-time-code" : "off",
      class: "otp-cell",
      "aria-label": `Verification character ${i + 1} of ${length}`,
      oninput: (e) => {
        const val = e.target.value.replace(/[^a-zA-Z0-9]/g, "").toUpperCase();
        e.target.value = val.slice(0, 1);
        setInlineAlert(alertSlot, "");
        if (val && i < length - 1) inputs[i + 1].focus();
      },
      onkeydown: (e) => {
        if (e.key === "Backspace" && !e.target.value && i > 0) {
          inputs[i - 1].focus();
        } else if (e.key === "ArrowLeft" && i > 0) {
          inputs[i - 1].focus();
        } else if (e.key === "ArrowRight" && i < length - 1) {
          inputs[i + 1].focus();
        }
      },
      onpaste: (e) => {
        e.preventDefault();
        const text = e.clipboardData?.getData("text") || "";
        syncValueFromPaste(text);
      },
    });
    inputs.push(cell);
    grid.appendChild(cell);
  }

  const updateCountdowns = () => {
    const mins = Math.floor(expLeft / 60);
    const secs = String(expLeft % 60).padStart(2, "0");
    expiryLabel.textContent = expLeft > 0 ? `Expires in ${mins}:${secs}` : "Code expired";

    if (resendLeft > 0) {
      resendBtn.disabled = true;
      resendBtn.textContent = `Resend in ${resendLeft}s`;
    } else {
      resendBtn.disabled = false;
      resendBtn.textContent = "Resend Code";
    }
  };

  const startTimers = (newExp = expirySeconds, newResend = resendCooldownSeconds) => {
    expLeft = newExp;
    resendLeft = newResend;
    expiresAt = Date.now() + newExp * 1000;
    resendAt = Date.now() + newResend * 1000;
    clearInterval(expiryTimer);
    clearInterval(resendTimer);
    updateCountdowns();
    expiryTimer = setInterval(() => {
      expLeft = Math.max(0, Math.ceil((expiresAt - Date.now()) / 1000));
      updateCountdowns();
    }, 1000);
    resendTimer = setInterval(() => {
      resendLeft = Math.max(0, Math.ceil((resendAt - Date.now()) / 1000));
      updateCountdowns();
    }, 1000);
  };

  resendBtn.addEventListener("click", async () => {
    setInlineAlert(alertSlot, "");
    resendBtn.disabled = true;
    try {
      await onResend?.();
      for (const cell of inputs) cell.value = "";
      inputs[0]?.focus();
      startTimers(expirySeconds, resendCooldownSeconds);
      showToast("Verification code resent", "info", "Check your inbox for the new 8-character code.");
    } catch (err) {
      const msg = err.message || "Could not resend verification code.";
      setInlineAlert(alertSlot, msg, "danger");
      showToast("Resend failed", "danger", msg);
    }
  });

  const form = el(
    "form",
    {
      novalidate: true,
      onsubmit: async (e) => {
        e.preventDefault();
        setInlineAlert(alertSlot, "");
        const code = getValue();
        if (code.length !== length) {
          const msg = `Enter all ${length} characters of your verification code.`;
          setInlineAlert(alertSlot, msg, "warning");
          showToast("Incomplete code", "warning", msg);
          return;
        }
        verifyBtn.disabled = true;
        verifyBtn.textContent = "Verifying...";
        try {
          await onSubmit(code);
        } catch (err) {
          const msg = err.message || "Invalid or expired verification code.";
          setInlineAlert(alertSlot, msg, "danger");
          showToast("Verification failed", "danger", msg);
        } finally {
          verifyBtn.disabled = false;
          verifyBtn.textContent = "Verify & Continue";
        }
      },
    },
    [
      el("p", { class: "text-sm text-muted", text: "Enter the 8-character code sent to your email address." }),
      grid,
      alertSlot,
      el("div", { style: "display:flex;justify-content:space-between;align-items:center;margin:10px 0 18px;" }, [
        expiryLabel,
        resendBtn,
      ]),
      verifyBtn,
    ]
  );

  startTimers();
  setTimeout(() => inputs[0]?.focus(), 50);

  return {
    node: form,
    destroy: () => {
      clearInterval(expiryTimer);
      clearInterval(resendTimer);
    },
  };
}
