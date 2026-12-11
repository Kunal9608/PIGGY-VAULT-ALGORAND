/**
 * Investor Profile & Preferences.
 */
import { api } from "../api/client.js";
import { setThemePreference } from "../core/theme.js";
import { clear, el, renderPageSkeleton, showToast } from "../utils/dom.js";

export async function render(container) {
  renderPageSkeleton(container, "profile");
  const profile = await api.get("/users/profile");
  clear(container);
  const s = profile.settings || {};

  const themeSelect = el("select", { class: "form-select" }, [
    el("option", { value: "system", text: "System Default", selected: s.theme_preference === "system" }),
    el("option", { value: "light", text: "Light Theme", selected: s.theme_preference === "light" }),
    el("option", { value: "dark", text: "Dark Theme", selected: s.theme_preference === "dark" }),
  ]);
  const currencySelect = el("select", { class: "form-select" }, [
    el("option", { value: "INR", text: "INR + ALGO", selected: s.display_currency === "INR" }),
    el("option", { value: "ALGO", text: "ALGO Only", selected: s.display_currency === "ALGO" }),
  ]);

  const form = el(
    "form",
    {
      class: "card card-body",
      onsubmit: async (e) => {
        e.preventDefault();
        await api.patch("/users/settings", {
          theme_preference: themeSelect.value,
          display_currency: currencySelect.value,
        });
        setThemePreference(themeSelect.value);
        showToast("Preferences saved.", "success");
      },
    },
    [
      el("h2", { class: "section-title", style: "margin-bottom:14px;", text: "Account Profile & Preferences" }),
      el("div", { class: "grid-2", style: "margin-bottom:16px;" }, [
        el("div", {}, [el("div", { class: "text-xs text-faint", text: "Full Name" }), el("strong", { text: profile.full_name })]),
        el("div", {}, [el("div", { class: "text-xs text-faint", text: "Username" }), el("strong", { text: profile.username })]),
        el("div", {}, [el("div", { class: "text-xs text-faint", text: "Verified Email" }), el("strong", { text: profile.email })]),
        el("div", {}, [el("div", { class: "text-xs text-faint", text: "Account Status" }), el("span", { class: "badge badge-success", text: profile.status })]),
      ]),
      el("div", { class: "grid-2" }, [
        el("div", { class: "form-field" }, [el("label", { class: "form-label", text: "Theme Preference" }), themeSelect]),
        el("div", { class: "form-field" }, [el("label", { class: "form-label", text: "Display Currency" }), currencySelect]),
      ]),
      el("button", { type: "submit", class: "btn btn-primary" }, "Save Preferences"),
    ]
  );
  container.appendChild(form);
}
