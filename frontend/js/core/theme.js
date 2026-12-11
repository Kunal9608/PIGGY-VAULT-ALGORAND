/**
 * Persistent Light / Dark / System Theme Manager.
 */
const STORAGE_KEY = "piggyvault-theme";

export function getThemePreference() {
  return localStorage.getItem(STORAGE_KEY) || "system";
}

export function resolveEffectiveTheme(pref = getThemePreference()) {
  if (pref === "dark" || pref === "light") return pref;
  return window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

export function applyTheme(pref = getThemePreference()) {
  const effective = resolveEffectiveTheme(pref);
  document.documentElement.setAttribute("data-theme", effective);
  return effective;
}

export function setThemePreference(pref) {
  localStorage.setItem(STORAGE_KEY, pref);
  return applyTheme(pref);
}

export function toggleTheme() {
  const current = resolveEffectiveTheme();
  const next = current === "dark" ? "light" : "dark";
  return setThemePreference(next);
}

applyTheme();
if (window.matchMedia) {
  window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => {
    if (getThemePreference() === "system") applyTheme("system");
  });
}
