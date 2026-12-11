/**
 * Admin Operational Diagnostics, Audit Logs, & Security Events.
 */
import { api } from "../api/client.js";
import { clear, el, fmtDateTime, renderPageSkeleton } from "../utils/dom.js";

export async function render(container) {
  renderPageSkeleton(container, "dashboard");
  const [diag, logs] = await Promise.all([
    api.get("/admin/health/diagnostics"),
    api.get("/admin/audit-logs?limit=40"),
  ]);
  clear(container);

  container.appendChild(
    el("div", { class: "kpi-grid" }, [
      el("div", { class: "kpi-card" }, [el("div", { class: "kpi-label", text: "PostgreSQL" }), el("div", { class: "kpi-value", text: diag.database.toUpperCase() })]),
      el("div", { class: "kpi-card" }, [el("div", { class: "kpi-label", text: "Redis" }), el("div", { class: "kpi-value", text: diag.redis.toUpperCase() })]),
      el("div", { class: "kpi-card" }, [el("div", { class: "kpi-label", text: "Algod / Indexer" }), el("div", { class: "kpi-value", text: `${diag.algod} / ${diag.indexer}` })]),
      el("div", { class: "kpi-card" }, [el("div", { class: "kpi-label", text: "Email / Job Queues" }), el("div", { class: "kpi-value tabular", text: `${diag.pending_emails} / ${diag.failed_jobs}` })]),
    ])
  );

  container.appendChild(
    el("div", { class: "grid-2" }, [
      el("div", { class: "card" }, [
        el("div", { class: "card-header" }, el("h3", { class: "section-title", text: "Audit Logs" })),
        el("div", { class: "table-wrap" }, [
          el("table", { class: "data-table" }, [
            el("thead", {}, el("tr", {}, [el("th", { text: "Action" }), el("th", { text: "Resource" }), el("th", { text: "Time" })])),
            el("tbody", {}, (logs.audit_logs || []).map((a) =>
              el("tr", {}, [
                el("td", { class: "font-mono text-xs", text: a.action }),
                el("td", { class: "text-xs", text: a.resource_type }),
                el("td", { class: "text-xs text-muted", text: fmtDateTime(a.created_at) }),
              ])
            )),
          ]),
        ]),
      ]),
      el("div", { class: "card" }, [
        el("div", { class: "card-header" }, el("h3", { class: "section-title", text: "Security Events" })),
        el("div", { class: "table-wrap" }, [
          el("table", { class: "data-table" }, [
            el("thead", {}, el("tr", {}, [el("th", { text: "Event" }), el("th", { text: "Severity" }), el("th", { text: "Time" })])),
            el("tbody", {}, (logs.security_events || []).map((s) =>
              el("tr", {}, [
                el("td", { class: "text-xs", text: s.event_type }),
                el("td", {}, el("span", { class: "badge badge-warning", text: s.severity })),
                el("td", { class: "text-xs text-muted", text: fmtDateTime(s.created_at) }),
              ])
            )),
          ]),
        ]),
      ]),
    ])
  );
}
