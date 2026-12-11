/**
 * Client-Side History API Router with Role Guards and Lazy Module Loading.
 */
import { store } from "../store/store.js";
import { clear, renderPageSkeleton } from "../utils/dom.js";
import { renderAppShell } from "../core/shell.js";

const ROUTES = {
  "/": { access: "public", load: () => import("../auth/login.js") },
  "/login": { access: "public", load: () => import("../auth/login.js") },
  "/register": { access: "public", load: () => import("../auth/register.js") },

  "/investor/overview": { access: "investor", title: "Overview", skeleton: "dashboard", load: () => import("../investor/overview.js") },
  "/investor/vaults": { access: "investor", title: "My Vaults", skeleton: "cards", load: () => import("../investor/vaults.js") },
  "/investor/create-vault": { access: "investor", title: "Create Vault", skeleton: "form", load: () => import("../investor/create_vault.js") },
  "/investor/transactions": { access: "investor", title: "Transactions", skeleton: "list", load: () => import("../investor/transactions.js") },
  "/investor/wallet": { access: "investor", title: "Wallet", skeleton: "cards", load: () => import("../investor/wallet.js") },
  "/investor/analytics": { access: "investor", title: "Analytics", skeleton: "dashboard", load: () => import("../investor/analytics.js") },
  "/investor/notifications": { access: "investor", title: "Notifications", skeleton: "list", load: () => import("../investor/notifications.js") },
  "/investor/profile": { access: "investor", title: "Profile", skeleton: "profile", load: () => import("../investor/profile.js") },
  "/investor/security": { access: "investor", title: "Security", skeleton: "list", load: () => import("../investor/security.js") },
  "/investor/support": { access: "investor", title: "Help & Support", skeleton: "form", load: () => import("../investor/support.js") },

  "/admin/overview": { access: "admin", title: "Admin Overview", skeleton: "dashboard", load: () => import("../admin/overview.js") },
  "/admin/users": { access: "admin", title: "User Management", skeleton: "list", load: () => import("../admin/users.js") },
  "/admin/monitoring": { access: "admin", title: "Financial Monitoring", skeleton: "dashboard", load: () => import("../admin/monitoring.js") },
  "/admin/health": { access: "admin", title: "Operations & Audit", skeleton: "dashboard", load: () => import("../admin/health.js") },
};

export function navigate(path, { replace = false } = {}) {
  if (window.location.pathname !== path) {
    if (replace) window.history.replaceState({}, "", path);
    else window.history.pushState({}, "", path);
  }
  return renderCurrentRoute();
}

export async function renderCurrentRoute() {
  let path = window.location.pathname || "/";
  if (path.length > 1 && path.endsWith("/")) path = path.slice(0, -1);

  const user = store.state.user;
  const isAdmin = Boolean(user?.roles?.includes("admin"));

  let route = ROUTES[path];
  if (!route) {
    path = user ? (isAdmin ? "/admin/overview" : "/investor/overview") : "/login";
    window.history.replaceState({}, "", path);
    route = ROUTES[path];
  }

  if (route.access === "public" && user) {
    const dest = isAdmin ? "/admin/overview" : "/investor/overview";
    return navigate(dest, { replace: true });
  }
  if (route.access !== "public" && !user) {
    return navigate("/login", { replace: true });
  }
  if (route.access === "admin" && !isAdmin) {
    return navigate("/investor/overview", { replace: true });
  }

  const root = document.getElementById("app-root");
  if (!root) return;

  if (route.access === "public") {
    const mod = await route.load();
    clear(root);
    await mod.render(root, { navigate });
  } else {
    const container = renderAppShell(root, { activePath: path, title: route.title, navigate });
    renderPageSkeleton(container, route.skeleton || "list");
    const mod = await route.load();
    await mod.render(container, { navigate });
  }
}

window.addEventListener("popstate", () => {
  renderCurrentRoute();
});
