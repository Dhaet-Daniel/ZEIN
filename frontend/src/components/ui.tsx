import type { ReactNode } from "react";
import { formatDate } from "../lib/format";

type Tone = "green" | "amber" | "red" | "slate" | "blue" | "purple" | "dark";

const TONE_CLASSES: Record<Tone, string> = {
  green: "bg-brand-50 text-brand-700 ring-1 ring-brand-200",
  amber: "bg-amber-50 text-amber-700 ring-1 ring-amber-200",
  red: "bg-rose-50 text-rose-700 ring-1 ring-rose-200",
  slate: "bg-slate-100 text-slate-600 ring-1 ring-slate-200",
  blue: "bg-sky-50 text-sky-700 ring-1 ring-sky-200",
  purple: "bg-violet-50 text-violet-700 ring-1 ring-violet-200",
  dark: "bg-ink-900 text-white ring-1 ring-ink-800",
};

export function Badge({
  children,
  tone = "slate",
  className = "",
}: {
  children: ReactNode;
  tone?: Tone;
  className?: string;
}) {
  return <span className={`badge ${TONE_CLASSES[tone]} ${className}`}>{children}</span>;
}

export function RiskBadge({ level }: { level?: string | null }) {
  const map: Record<string, { tone: Tone; label: string }> = {
    high: { tone: "red", label: "High risk" },
    medium: { tone: "amber", label: "Medium risk" },
    low: { tone: "green", label: "Low risk" },
    insufficient_data: { tone: "slate", label: "Insufficient data" },
  };
  const item = map[level || ""] || { tone: "slate" as Tone, label: level || "Unknown" };
  return <Badge tone={item.tone}>{item.label}</Badge>;
}

export function StatusBadge({ status }: { status?: string | null }) {
  const map: Record<string, { tone: Tone; label: string }> = {
    surplus: { tone: "green", label: "Surplus" },
    deficit: { tone: "red", label: "Deficit" },
    balanced: { tone: "slate", label: "Balanced" },
    insufficient_data: { tone: "slate", label: "Insufficient data" },
    potential_supply_gap: { tone: "amber", label: "Potential supply gap" },
    potential_surplus: { tone: "blue", label: "Potential surplus" },
    actual: { tone: "green", label: "Actual" },
    projected: { tone: "blue", label: "Projected" },
    estimated: { tone: "amber", label: "Estimated" },
    completed: { tone: "green", label: "Completed" },
    completed_with_issues: { tone: "amber", label: "Completed with issues" },
    failed: { tone: "red", label: "Failed" },
    current: { tone: "green", label: "Fresh" },
    stale: { tone: "amber", label: "Stale" },
    no_data: { tone: "slate", label: "No data" },
    open: { tone: "amber", label: "Open" },
  };
  const item = map[status || ""] || { tone: "slate" as Tone, label: status || "Unknown" };
  return <Badge tone={item.tone}>{item.label}</Badge>;
}

export function SeverityBadge({ severity }: { severity?: string | null }) {
  if (severity === "high") return <Badge tone="red">High</Badge>;
  if (severity === "warning") return <Badge tone="amber">Warning</Badge>;
  if (severity === "error") return <Badge tone="red">Error</Badge>;
  return <Badge tone="blue">Info</Badge>;
}

export function Card({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <div className={`card ${className}`}>{children}</div>;
}

export function Section({
  title,
  description,
  actions,
  children,
  className = "",
}: {
  title: string;
  description?: string;
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={`card ${className}`}>
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-200 px-5 py-4">
        <div>
          <h2 className="section-title">{title}</h2>
          {description ? <p className="mt-1 max-w-3xl text-sm text-slate-500">{description}</p> : null}
        </div>
        {actions ? <div className="flex flex-wrap items-center gap-2">{actions}</div> : null}
      </div>
      <div className="p-5">{children}</div>
    </section>
  );
}

export function StatCard({
  label,
  value,
  unit,
  period,
  source,
  definition,
  tone = "dark",
}: {
  label: string;
  value: ReactNode;
  unit?: string;
  period?: string | null;
  source?: string;
  definition?: string;
  tone?: Tone;
}) {
  return (
    <div className="card card-pad flex flex-col justify-between">
      <div>
        <p className="label">{label}</p>
        <p className="mt-2 flex items-baseline gap-1.5">
          <span className="stat">{value}</span>
          {unit ? <span className="text-sm font-medium text-slate-500">{unit}</span> : null}
        </p>
      </div>
      <div className="mt-3 space-y-1">
        {period ? (
          <p className="text-xs text-slate-500">
            Period: <span className="font-medium text-slate-600">{period}</span>
          </p>
        ) : null}
        {source ? (
          <span className={`badge ${TONE_CLASSES[tone]}`}>{source}</span>
        ) : null}
        {definition ? <p className="text-xs leading-relaxed text-slate-400">{definition}</p> : null}
      </div>
    </div>
  );
}

export function PageHeader({
  title,
  description,
  actions,
}: {
  title: string;
  description: string;
  actions?: ReactNode;
}) {
  return (
    <div className="mb-5 flex flex-wrap items-start justify-between gap-3">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-ink-950">{title}</h1>
        <p className="mt-1 max-w-3xl text-sm text-slate-500">{description}</p>
      </div>
      {actions ? <div className="flex flex-wrap items-center gap-2">{actions}</div> : null}
    </div>
  );
}

export function FilterBar({ children }: { children: ReactNode }) {
  return (
    <div className="mb-5 flex flex-wrap items-end gap-3 rounded-xl border border-slate-200 bg-white px-4 py-3 shadow-card">
      {children}
    </div>
  );
}

export function Field({
  label,
  children,
  className = "",
}: {
  label: string;
  children: ReactNode;
  className?: string;
}) {
  return (
    <label className={`flex flex-col gap-1 ${className}`}>
      <span className="label">{label}</span>
      {children}
    </label>
  );
}

export function Loading({ label = "Loading intelligence…" }: { label?: string }) {
  return (
    <div className="flex items-center gap-3 rounded-xl border border-slate-200 bg-white px-5 py-6 text-sm text-slate-500">
      <span className="h-4 w-4 animate-spin rounded-full border-2 border-slate-300 border-t-brand-600" />
      {label}
    </div>
  );
}

export function ErrorBox({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="rounded-xl border border-rose-200 bg-rose-50 px-5 py-4">
      <p className="text-sm font-semibold text-rose-700">Something went wrong</p>
      <p className="mt-1 text-sm text-rose-600">{message}</p>
      {onRetry ? (
        <button type="button" onClick={onRetry} className="btn-ghost mt-3">
          Retry
        </button>
      ) : null}
    </div>
  );
}

export function EmptyState({ title, message }: { title: string; message: string }) {
  return (
    <div className="rounded-lg border border-dashed border-slate-300 bg-slate-50 px-5 py-8 text-center">
      <p className="text-sm font-semibold text-slate-700">{title}</p>
      <p className="mx-auto mt-1 max-w-xl text-sm text-slate-500">{message}</p>
    </div>
  );
}

export function DemoBanner() {
  return (
    <div className="border-b border-amber-200 bg-amber-50 px-4 py-2 text-xs text-amber-800 lg:px-8">
      <span className="mr-2 inline-flex items-center rounded bg-amber-200/70 px-1.5 py-0.5 font-bold uppercase tracking-wide">
        Demo data
      </span>
      Synthetic demonstration data only. Not official Zambian statistics and no institutional
      data-sharing agreement is implied.
    </div>
  );
}

export function FreshnessStrip({
  datasets,
}: {
  datasets: Array<{ dataset_id: string; dataset_name: string; status: string; staleness_days?: number | null; domain?: string }>;
}) {
  if (!datasets?.length) return null;
  return (
    <div role="list" aria-label="Dataset freshness" className="flex flex-wrap gap-2">
      {datasets.map((dataset) => (
        <span
          key={dataset.dataset_id}
          role="listitem"
          className="inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs"
          title={`${dataset.dataset_name} · ${dataset.domain || ""}`}
        >
          <span
            aria-hidden
            className={`h-2 w-2 rounded-full ${
              dataset.status === "current"
                ? "bg-brand-500"
                : dataset.status === "stale"
                ? "bg-amber-500"
                : "bg-slate-400"
            }`}
          />
          <span className="font-medium text-slate-700">{dataset.dataset_name}</span>
          <span className="text-slate-400">
            {dataset.status === "current"
              ? "fresh"
              : dataset.status === "stale"
              ? `${dataset.staleness_days ?? "?"}d stale`
              : "no data"}
          </span>
        </span>
      ))}
    </div>
  );
}

export function SourceLine({
  source,
  period,
  staleness,
  quality,
}: {
  source?: string | null;
  period?: string | null;
  staleness?: number | null;
  quality?: string | null;
}) {
  return (
    <p className="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-slate-400">
      {source ? <span>Source: {source}</span> : null}
      {period ? <span>· Period: {period}</span> : null}
      {staleness !== null && staleness !== undefined ? <span>· {staleness}d since latest observation</span> : null}
      {quality ? <span>· Quality: {quality}</span> : null}
    </p>
  );
}

export function CaveatList({ caveats, tone = "amber" }: { caveats?: string[]; tone?: Tone }) {
  if (!caveats?.length) return null;
  return (
    <ul className={`space-y-1 rounded-lg p-3 text-xs ${TONE_CLASSES[tone]}`}>
      {caveats.map((caveat) => (
        <li key={caveat} className="flex gap-1.5">
          <span aria-hidden>•</span>
          <span>{caveat}</span>
        </li>
      ))}
    </ul>
  );
}

export function JsonBlock({ data, label = "Technical details" }: { data: unknown; label?: string }) {
  if (data === null || data === undefined) return null;
  return (
    <details className="group rounded-lg border border-slate-200 bg-slate-50">
      <summary className="cursor-pointer select-none px-3 py-2 text-xs font-semibold text-slate-600">
        {label}
      </summary>
      <pre className="max-h-64 overflow-auto border-t border-slate-200 px-3 py-2 text-[11px] leading-relaxed text-slate-600">
        {JSON.stringify(data, null, 2)}
      </pre>
    </details>
  );
}

export function HumanReviewNote({ children }: { children?: ReactNode }) {
  return (
    <div className="rounded-lg border border-violet-200 bg-violet-50 px-3 py-2 text-xs text-violet-700">
      <span className="font-semibold">Decision support · human review required. </span>
      {children || "ZEIN informs; authorised people decide. This is not an operational instruction."}
    </div>
  );
}

export function DateStamp({ value }: { value?: string | null }) {
  return <span className="text-xs text-slate-400">{value ? formatDate(value) : "—"}</span>;
}
