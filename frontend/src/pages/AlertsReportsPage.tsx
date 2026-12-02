import { useAuth } from "../context/AuthContext";
import {
  Badge,
  CaveatList,
  EmptyState,
  ErrorBox,
  JsonBlock,
  Loading,
  PageHeader,
  Section,
  SeverityBadge,
  StatCard,
  StatusBadge,
} from "../components/ui";
import { formatDateTime, formatNumber, formatPct } from "../lib/format";
import { useApi } from "../lib/useApi";

function downloadJson(filename: string, data: unknown) {
  const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}

export function AlertsReportsPage() {
  const { can } = useAuth();
  const alerts = useApi<any>("/dashboard/alerts?commodity_id=MAIZE");
  const reports = useApi<any>("/dashboard/reports?commodity_id=MAIZE");
  const audit = useApi<any>(can("admin", "auditor") ? "/audit-events" : null);

  const counts = alerts.data?.counts_by_severity;

  return (
    <div>
      <PageHeader
        title="Alerts & Reports"
        description="Material signals, export-ready summaries and, for authorised roles, the audit trail. Exports preserve source dates, caveats and access restrictions."
        actions={
          <>
            <button type="button" className="btn-ghost no-print" onClick={() => window.print()}>
              Print / Save PDF
            </button>
            <button
              type="button"
              className="btn-primary no-print"
              disabled={!reports.data}
              onClick={() => reports.data && downloadJson(`${reports.data.report_id}.json`, reports.data)}
            >
              Download report JSON
            </button>
          </>
        }
      />

      <div className="space-y-6">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <StatCard label="High-severity alerts" value={counts?.high ?? "—"} source="Alerts" />
          <StatCard label="Warnings" value={counts?.warning ?? "—"} source="Alerts" />
          <StatCard label="Informational" value={counts?.info ?? "—"} source="Alerts" />
        </div>

        <Section
          title="Alerts"
          description="Each alert links to the evidence that triggered it. Alerts support review; they are not automated decisions."
          actions={<Badge tone="amber">{alerts.data?.count ?? 0} total</Badge>}
        >
          {alerts.loading ? <Loading /> : null}
          {alerts.error ? <ErrorBox message={alerts.error} onRetry={alerts.reload} /> : null}
          {alerts.data ? (
            alerts.data.alerts.length ? (
              <div className="space-y-2">
                {alerts.data.alerts.map((alert: any) => (
                  <div key={alert.id} className="rounded-lg border border-slate-200 px-4 py-3">
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div>
                        <p className="text-sm font-semibold text-slate-800">{alert.title}</p>
                        <p className="mt-0.5 text-xs text-slate-500">{alert.message}</p>
                      </div>
                      <div className="flex items-center gap-2">
                        <Badge tone="slate">{alert.domain}</Badge>
                        <SeverityBadge severity={alert.severity} />
                      </div>
                    </div>
                    <JsonBlock data={alert.evidence} label="Alert evidence" />
                  </div>
                ))}
              </div>
            ) : (
              <EmptyState title="No alerts" message="No material alerts are active." />
            )
          ) : null}
        </Section>

        <Section
          title="National Agriculture & Market report"
          description={reports.data ? `Generated ${formatDateTime(reports.data.generated_at)} · ${reports.data.report_id}` : "Export-ready summary composed from the other components."}
          actions={<Badge tone="blue">Caveats preserved</Badge>}
        >
          {reports.loading ? <Loading label="Composing report…" /> : null}
          {reports.error ? <ErrorBox message={reports.error} onRetry={reports.reload} /> : null}
          {reports.data ? (
            <div className="space-y-5">
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-3">
                {reports.data.sections.executive_indicators.map((indicator: any) => (
                  <div key={indicator.key} className="rounded-lg border border-slate-200 p-3">
                    <p className="label">{indicator.label}</p>
                    <p className="mt-1 text-xl font-bold text-slate-800">
                      {indicator.value === null
                        ? "—"
                        : indicator.unit === "%"
                        ? formatPct(indicator.value)
                        : formatNumber(indicator.value, indicator.unit === "ZMW/kg" ? 2 : 0)}
                      {indicator.unit && indicator.unit !== "%" ? (
                        <span className="ml-1 text-xs font-medium text-slate-400">{indicator.unit}</span>
                      ) : null}
                    </p>
                    <p className="mt-1 text-[11px] text-slate-400">{indicator.source}</p>
                  </div>
                ))}
              </div>

              <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                <div className="rounded-lg border border-slate-200 p-3">
                  <p className="label">Data freshness</p>
                  <div className="mt-2 space-y-1.5">
                    {reports.data.sections.data_freshness.datasets.map((dataset: any) => (
                      <div key={dataset.dataset_id} className="flex items-center justify-between gap-2 text-xs">
                        <span className="text-slate-600">{dataset.dataset_name}</span>
                        <StatusBadge status={dataset.status} />
                      </div>
                    ))}
                  </div>
                </div>
                <div className="rounded-lg border border-slate-200 p-3">
                  <p className="label">Relationship chain</p>
                  <p className="mt-2 text-xs leading-relaxed text-slate-600">
                    {reports.data.sections.relationships.narrative}
                  </p>
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {reports.data.sections.relationships.links.map((link: any) => (
                      <span key={link.code} className="chip">
                        {link.code}: {link.summary?.weighted_correlation?.toFixed(2) ?? "n/e"}
                      </span>
                    ))}
                  </div>
                  <p className="mt-2 text-[11px] text-amber-700">
                    Association only — not a causal claim.
                  </p>
                </div>
              </div>

              <div>
                <p className="mb-2 text-sm font-semibold text-slate-800">Forecasts in report</p>
                {reports.data.sections.forecasts.length ? (
                  <div className="grid grid-cols-1 gap-2 md:grid-cols-2">
                    {reports.data.sections.forecasts.map((forecast: any) => (
                      <div key={forecast.forecast_run_id} className="rounded-lg border border-slate-200 px-3 py-2 text-xs">
                        <p className="font-semibold text-slate-700">{forecast.target}</p>
                        <p className="text-slate-500">
                          {forecast.first_period} → {forecast.last_period} · {forecast.model_family}
                        </p>
                        <p className="text-slate-400">MAE {formatNumber(forecast.evaluation?.mae, 2)}</p>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="text-xs text-slate-500">No completed forecast in this report.</p>
                )}
              </div>

              <CaveatList caveats={reports.data.caveats} />
              <JsonBlock data={reports.data} label="Full report payload" />
            </div>
          ) : null}
        </Section>

        <Section
          title="Audit trail"
          description="Privileged actions, submissions, approvals and model publication are recorded. Visible to administrators and auditors only."
          actions={<Badge tone="slate">Read-only</Badge>}
        >
          {!can("admin", "auditor") ? (
            <EmptyState
              title="Restricted"
              message="Your role does not have access to the audit trail. Sign in as an administrator or auditor to review it."
            />
          ) : audit.loading ? (
            <Loading />
          ) : audit.error ? (
            <ErrorBox message={audit.error} onRetry={audit.reload} />
          ) : audit.data ? (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[760px]">
                <thead>
                  <tr className="border-b border-slate-200">
                    <th scope="col" className="th">When</th>
                    <th scope="col" className="th">Actor</th>
                    <th scope="col" className="th">Action</th>
                    <th scope="col" className="th">Resource</th>
                    <th scope="col" className="th">Outcome</th>
                  </tr>
                </thead>
                <tbody>
                  {audit.data.events.slice(0, 40).map((event: any) => (
                    <tr key={event.id} className="border-b border-slate-100 last:border-0">
                      <td className="td text-slate-500">{formatDateTime(event.created_at)}</td>
                      <td className="td">{event.actor}</td>
                      <td className="td font-mono text-xs">{event.action}</td>
                      <td className="td text-slate-500">
                        {event.resource_type}
                        {event.resource_id ? ` · ${event.resource_id}` : ""}
                      </td>
                      <td className="td">
                        <Badge tone={event.outcome === "success" ? "green" : "red"}>{event.outcome}</Badge>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : null}
        </Section>
      </div>
    </div>
  );
}
