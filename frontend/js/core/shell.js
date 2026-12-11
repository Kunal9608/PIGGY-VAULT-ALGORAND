/**
 * Persistent Enterprise FinTech Application Shell (Sidebar + Topbar).
 */
import { api } from "../api/client.js";
import { stopRealtime } from "../realtime/sse.js";
import { store } from "../store/store.js";
import { clear, el, showToast } from "../utils/dom.js";
import { icon } from "../utils/icons.js";
import { resolveEffectiveTheme, toggleTheme } from "./theme.js";

const INVESTOR_NAV = [
  {
    group: "Portfolio",
    items: [
      { path: "/investor/overview", label: "Overview", icon: "overview" },
      { path: "/investor/vaults", label: "My Vaults", icon: "vault" },
      { path: "/investor/create-vault", label: "Create Vault", icon: "plus" },
      { path: "/investor/transactions", label: "Transactions", icon: "tx" },
      { path: "/investor/analytics", label: "Analytics", icon: "analytics" },
    ],
  },
  {
    group: "Wallet & Account",
    items: [
      { path: "/investor/wallet", label: "Wallet", icon: "wallet" },
      { path: "/investor/notifications", label: "Notifications", icon: "bell" },
      { path: "/investor/profile", label: "Profile", icon: "user" },
      { path: "/investor/security", label: "Security", icon: "shield" },
      { path: "/investor/support", label: "Help & Support", icon: "help" },
    ],
  },
];

const ADMIN_NAV = [
  {
    group: "Administration",
    items: [
      { path: "/admin/overview", label: "Overview", icon: "overview" },
      { path: "/admin/users", label: "Users & Access", icon: "users" },
      { path: "/admin/monitoring", label: "Financial & Recon", icon: "vault" },
      { path: "/admin/health", label: "Ops & Audit Logs", icon: "activity" },
    ],
  },
];

export function renderAppShell(root, { activePath, title, navigate }) {
  clear(root);
  const user = store.state.user;
  const isAdmin = Boolean(user?.roles?.includes("admin"));
  const navGroups = isAdmin ? ADMIN_NAV : INVESTOR_NAV;

  const sidebar = el("aside", { class: "sidebar", id: "app-sidebar" });
  sidebar.appendChild(
    el("div", { class: "sidebar-header" }, [
      el("img", { src: "/assets/brand/logo.svg", alt: "PIGGY VAULT", width: 32, height: 32 }),
      el("div", {}, [
        el("div", { class: "font-display", style: "font-weight:700;font-size:14px;", text: "PIGGY VAULT" }),
        el("div", { class: "text-xs text-faint", text: isAdmin ? "Admin Console" : "Non-Custodial SaaS" }),
      ]),
    ])
  );

  for (const grp of navGroups) {
    sidebar.appendChild(el("div", { class: "nav-group-title", text: grp.group }));
    for (const item of grp.items) {
      const btn = el(
        "button",
        {
          type: "button",
          class: `nav-item ${activePath === item.path ? "active" : ""}`,
          onclick: () => {
            sidebar.classList.remove("is-open");
            navigate(item.path);
          },
        },
        [icon(item.icon, 16), el("span", { text: item.label })]
      );
      sidebar.appendChild(btn);
    }
  }

  sidebar.appendChild(
    el("div", { style: "margin-top:auto;padding-top:16px;border-top:1px solid var(--border);" }, [
      el(
        "button",
        {
          type: "button",
          class: "nav-item text-danger",
          onclick: async () => {
            try {
              await api.post("/auth/logout", {});
            } catch {
              // ignore
            }
            stopRealtime();
            store.clearSession();
            navigate("/login", { replace: true });
          },
        },
        [icon("logout", 16), el("span", { text: "Sign Out" })]
      ),
    ])
  );

  const price = store.state.priceQuote;
  const priceText = price?.price_inr
    ? `1 ALGO = ₹${Number(price.price_inr).toFixed(2)}${price.is_stale ? " (Stale)" : ""}`
    : "ALGO/INR Unavailable";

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

  const notifBtn = el(
    "button",
    {
      type: "button",
      class: "btn btn-ghost btn-sm",
      "aria-label": "Notifications",
      onclick: () => navigate(isAdmin ? "/admin/health" : "/investor/notifications"),
    },
    [
      icon("bell", 16),
      store.state.unreadCount > 0
        ? el("span", { class: "badge badge-info", text: String(store.state.unreadCount) })
        : null,
    ]
  );

  const topbar = el("header", { class: "topbar" }, [
    el("div", { class: "topbar-left" }, [
      el(
        "button",
        {
          type: "button",
          class: "btn btn-ghost btn-sm mobile-menu-btn",
          "aria-label": "Open menu",
          onclick: () => sidebar.classList.toggle("is-open"),
        },
        [icon("menu", 18)]
      ),
      el("div", {}, [
        el("div", { class: "text-xs text-faint", text: isAdmin ? "Admin / " + title : "Investor / " + title }),
        el("div", { class: "font-display", style: "font-weight:700;font-size:15px;", text: title }),
      ]),
    ]),
    el("div", { class: "topbar-right" }, [
      el("span", { class: "badge badge-neutral tabular", text: priceText }),
      el("span", {
        class: `badge ${store.state.sseStatus === "connected" ? "badge-success" : "badge-warning"}`,
        text: store.state.sseStatus === "connected" ? "Live" : "Syncing",
      }),
      notifBtn,
      themeBtn,
      el("span", { class: "text-sm", style: "font-weight:600;", text: user?.username || "" }),
    ]),
  ]);

  const content = el("main", { class: "page-content page-enter", id: "page-content" });
  const mainColumn = el("div", { class: "main-column" }, [topbar, content]);
  const shell = el("div", { class: "app-shell" }, [sidebar, mainColumn]);
  root.appendChild(shell);
  return content;
}
