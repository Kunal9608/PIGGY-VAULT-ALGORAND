/**
 * Safe DOM Construction & Formatting Utilities (Zero innerHTML of untrusted content).
 */

export function el(tag, attrs = {}, children = []) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "class" || k === "className") {
      node.className = String(v);
    } else if (k === "text") {
      node.textContent = String(v);
    } else if (k === "dataset" && typeof v === "object") {
      for (const [dk, dv] of Object.entries(v)) {
        node.dataset[dk] = String(dv);
      }
    } else if (k.startsWith("on") && typeof v === "function") {
      node.addEventListener(k.slice(2).toLowerCase(), v);
    } else if (v === true) {
      node.setAttribute(k, "");
    } else {
      node.setAttribute(k, String(v));
    }
  }
  const list = Array.isArray(children) ? children : [children];
  for (const child of list) {
    if (child === null || child === undefined || child === false) continue;
    if (child instanceof Node) {
      node.appendChild(child);
    } else {
      node.appendChild(document.createTextNode(String(child)));
    }
  }
  return node;
}

export function clear(node) {
  while (node && node.firstChild) {
    node.removeChild(node.firstChild);
  }
}

function _skLine(w = "100%", h = 14) {
  return el("div", { class: "skeleton", style: `width:${w};height:${h}px;` });
}

function _skKpiCard() {
  return el("div", { class: "kpi-card", style: "display:flex;flex-direction:column;gap:10px;" }, [
    _skLine("48%", 11),
    _skLine("72%", 26),
    _skLine("60%", 11),
  ]);
}

export function renderPageSkeleton(container, variant = "list") {
  if (!container) return;
  if (container.querySelector(".skeleton-screen")) return;
  clear(container);

  const wrap = el("div", { class: "skeleton-screen", "aria-busy": "true", "aria-label": "Loading content" });
  if (variant === "dashboard") {
    wrap.appendChild(el("div", { class: "kpi-grid" }, [_skKpiCard(), _skKpiCard(), _skKpiCard(), _skKpiCard()]));
    wrap.appendChild(el("div", { class: "card", style: "padding:12px 14px;" }, _skLine("65%", 14)));
    wrap.appendChild(
      el("div", { class: "grid-2" }, [
        el("div", { class: "card" }, [
          el("div", { class: "card-header" }, [_skLine("170px", 18), _skLine("84px", 32)]),
          el("div", { class: "card-body", style: "display:flex;flex-direction:column;gap:14px;" }, [
            el("div", { style: "padding:12px;border:1px solid var(--border);border-radius:8px;display:flex;flex-direction:column;gap:8px;" }, [_skLine("55%", 14), _skLine("100%", 8), _skLine("70%", 11)]),
            el("div", { style: "padding:12px;border:1px solid var(--border);border-radius:8px;display:flex;flex-direction:column;gap:8px;" }, [_skLine("45%", 14), _skLine("100%", 8), _skLine("65%", 11)]),
          ]),
        ]),
        el("div", { class: "card" }, [
          el("div", { class: "card-header" }, [_skLine("190px", 18), _skLine("72px", 30)]),
          el("div", { class: "card-body", style: "display:flex;flex-direction:column;gap:12px;" }, [
            _skLine("100%", 36),
            _skLine("100%", 36),
            _skLine("100%", 36),
          ]),
        ]),
      ])
    );
  } else if (variant === "cards") {
    wrap.appendChild(
      el("div", { style: "display:flex;justify-content:space-between;align-items:center;" }, [
        el("div", { style: "display:flex;flex-direction:column;gap:8px;" }, [_skLine("210px", 24), _skLine("320px", 14)]),
        _skLine("120px", 40),
      ])
    );
    wrap.appendChild(
      el("div", { class: "grid-2" }, [0, 1, 2, 3].map(() =>
        el("div", { class: "card card-body", style: "display:flex;flex-direction:column;gap:12px;" }, [
          el("div", { style: "display:flex;justify-content:space-between;" }, [_skLine("45%", 18), _skLine("74px", 22)]),
          _skLine("100%", 8),
          el("div", { style: "display:flex;justify-content:space-between;" }, [_skLine("48%", 14), _skLine("24%", 14)]),
          el("div", { style: "display:flex;gap:10px;" }, [_skLine("86px", 34), _skLine("94px", 34)]),
        ])
      ))
    );
  } else if (variant === "profile") {
    wrap.appendChild(
      el("div", { class: "card card-body", style: "display:flex;flex-direction:column;gap:18px;" }, [
        _skLine("240px", 20),
        el("div", { class: "grid-2" }, [0, 1, 2, 3].map(() =>
          el("div", { style: "display:flex;flex-direction:column;gap:6px;" }, [_skLine("90px", 11), _skLine("170px", 16)])
        )),
        el("div", { class: "grid-2" }, [0, 1].map(() =>
          el("div", { style: "display:flex;flex-direction:column;gap:8px;" }, [_skLine("130px", 13), _skLine("100%", 42)])
        )),
        _skLine("150px", 40),
      ])
    );
  } else if (variant === "form") {
    wrap.appendChild(
      el("div", { class: "card card-body", style: "display:flex;flex-direction:column;gap:16px;" }, [
        _skLine("260px", 24),
        el("div", { class: "grid-2" }, [0, 1, 2, 3, 4, 5].map(() =>
          el("div", { style: "display:flex;flex-direction:column;gap:8px;" }, [_skLine("120px", 13), _skLine("100%", 42)])
        )),
        _skLine("100%", 68),
        _skLine("210px", 44),
      ])
    );
  } else {
    wrap.appendChild(
      el("div", { class: "card" }, [
        el("div", { class: "card-header" }, [_skLine("180px", 20), _skLine("160px", 34)]),
        el("div", { class: "card-body", style: "display:flex;flex-direction:column;gap:12px;" }, [
          _skLine("100%", 36),
          _skLine("100%", 42),
          _skLine("100%", 42),
          _skLine("100%", 42),
          _skLine("100%", 42),
        ]),
      ])
    );
  }
  container.appendChild(wrap);
}

export function fmtAlgo(microalgo) {
  const val = Number(microalgo || 0) / 1_000_000;
  return `${val.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 6 })} ALGO`;
}

export function fmtInr(microalgo, priceInr) {
  if (!priceInr) return "INR Unavailable";
  const inr = (Number(microalgo || 0) / 1_000_000) * Number(priceInr);
  return `₹${inr.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

export function fmtDate(iso) {
  if (!iso) return "—";
  const d = new Date(iso);
  return Number.isNaN(d.getTime())
    ? "—"
    : d.toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" });
}

export function fmtDateTime(iso) {
  if (!iso) return "—";
  const d = new Date(iso);
  return Number.isNaN(d.getTime())
    ? "—"
    : d.toLocaleString("en-IN", { day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });
}

import { icon } from "./icons.js";

export function showToast(message, variant = "info", subtitle = "") {
  const root = document.getElementById("toast-root");
  if (!root) return;
  const iconName = variant === "success" ? "check" : variant === "danger" || variant === "warning" ? "alert" : "info";
  const closeBtn = el("button", {
    type: "button",
    class: "toast-close",
    "aria-label": "Dismiss notification",
    onclick: () => toast.remove(),
  }, "×");

  const toast = el("div", { class: `toast toast-${variant}`, role: "status" }, [
    el("span", { class: "toast-icon" }, icon(iconName, 17)),
    el("div", { class: "toast-body" }, [
      el("div", { class: "toast-title", text: message }),
      subtitle ? el("div", { class: "toast-desc", text: subtitle }) : null,
    ]),
    closeBtn,
  ]);
  root.appendChild(toast);
  setTimeout(() => {
    if (toast.isConnected) toast.remove();
  }, 4800);
}

export function setInlineAlert(slot, message, variant = "danger") {
  clear(slot);
  if (!message) {
    slot.classList.add("hidden");
    return;
  }
  const iconName = variant === "success" ? "check" : variant === "danger" || variant === "warning" ? "alert" : "info";
  slot.className = `inline-alert inline-alert-${variant}`;
  slot.setAttribute("role", "alert");
  slot.appendChild(icon(iconName, 16));
  slot.appendChild(el("span", { text: message }));
}

export function showModal({ title, bodyNode, actions = [] }) {
  const root = document.getElementById("modal-root");
  if (!root) return () => {};
  clear(root);

  const close = () => clear(root);
  const backdrop = el("div", {
    class: "modal-backdrop",
    role: "dialog",
    "aria-modal": "true",
    onclick: (e) => { if (e.target === backdrop) close(); },
  });

  const footer = el(
    "div",
    { style: "display:flex;gap:10px;justify-content:flex-end;padding:14px 20px;border-top:1px solid var(--border);" },
    actions.map((a) =>
      el(
        "button",
        {
          type: "button",
          class: a.class || "btn btn-secondary",
          onclick: () => a.onClick?.(close),
        },
        a.label
      )
    )
  );

  const card = el("div", { class: "modal-card" }, [
    el("div", { class: "card-header" }, [
      el("h3", { class: "section-title", text: title }),
      el("button", { type: "button", class: "btn btn-ghost btn-sm", "aria-label": "Close modal", onclick: close }, "Close"),
    ]),
    el("div", { class: "card-body" }, bodyNode),
    actions.length ? footer : null,
  ]);

  backdrop.appendChild(card);
  root.appendChild(backdrop);
  return close;
}
