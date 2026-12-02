import { useEffect, useMemo, useState } from "react";
import { api } from "../lib/api";
import { useAuth } from "../context/AuthContext";
import { TrendChart } from "../components/Charts";
import {
  Badge,
  CaveatList,
  EmptyState,
  ErrorBox,
  Field,
  JsonBlock,
  Loading,
  PageHeader,
  Section,
  StatCard,
  StatusBadge,
} from "../components/ui";
import {
  DEMO_COMMODITIES,
  formatDateTime,
  formatNumber,
  formatPct,
  shortHash,
  titleCase,
} from "../lib/format";
import { useApi } from "../lib/useApi";

const TARGETS = [
  { code: "PRODUCTION_TONNES", label: "Crop production", definition: "MDEF-PROD" },
  { code: "MARKET_PRICE", label: "Market price", definition: "MDEF-PRICE" },
];

export function ForecastPage() {
  const { token, user, can } = useAuth();
  const [selectedRunId, setSelectedRunId] = useState<string | null>(null);
  const [target, setTarget] = useState("PRODUCTION_TONNES");
  const [commodity, setCommodity] = useState("MAIZE");
  const [geography, setGeography] = useState("");
  const [horizon, setHorizon] = useState(6);
  const [modelVersion, setModelVersion] = useState("");
  const [running, setRunning] = useState(false);
  const [runError, setRunError] = useState<string | null>(null);
  const [runSuccess, setRunSuccess] = useState<string | null>(null);

  const refs = useApi<any>("/reference/catalogue");
  const models = useApi<any>("/forecast/models");
  const runs = useApi<any>("/forecasts");
  const detail = useApi<any>(selectedRunId ? `/forecasts/${selectedRunId}` : null);

  const canRun = can("admin", "model_analyst");

  useEffect(() => {
    if (selectedRunId || !runs.data?.runs?.length) return;
    const completed = runs.data.runs.find((run: any) => run.status === "completed");
    setSelectedRunId(completed?.id || runs.data.runs[0].id);
  }, [runs.data, selectedRunId]);

  const targetDefinition = TARGETS.find((item) => item.code === target)?.definition;
  const versionsForTarget = useMemo(() => {
    const definition = models.data?.definitions?.find((item: any) => item.code === targetDefinition);
    return definition?.versions || [];
  }, [models.data, targetDefinition]);

  const chartData = useMemo(() => {
    const map = new Map<string, any>();
    for (const item of detail.data?.input_series || []) {
      map.set(item.period, { ...(map.get(item.period) || { period: item.period }), historical: item.value });
    }
    for (const item of detail.data?.values || []) {
      map.set(item.period, {
        ...(map.get(item.period) || { period: item.period }),
        forecast: item.value,
        lower: item.lower_bound,
        upper: item.upper_bound,
      });
    }
    return [...map.values()].sort((a, b) => a.period.localeCompare(b.period));
  }, [detail.data]);

  const backtestData = useMemo(() => {
    const evaluation = detail.data?.evaluation;
    if (!evaluation?.test_periods) return [];
    return evaluation.test_periods.map((period: string, index: number) => ({
      period,
      actual: evaluation.actuals?.[index],
      predicted: evaluation.predictions?.[index],
    }));
  }, [detail.data]);

  async function submitForecast() {
    if (!token) return;
    setRunning(true);
    setRunError(null);
    setRunSuccess(null);
    try {
      const result = await api<any>("/forecast-jobs", {
        method: "POST",
        token,
        body: {
          target_code: target,
          commodity_id: commodity,
          geography_id: geography || null,
          horizon_months: Number(horizon),
          model_version_id: modelVersion || null,
        },
      });
      setSelectedRunId(result.forecast_run_id);
      setRunSuccess(`Forecast ${result.status}: ${result.forecast_run_id}`);
      runs.reload();
    } catch (err: any) {
      setRunError(err?.message || "Forecast job failed");
    } finally {
      setRunning(false);
    }
  }

  const evaluation = detail.data?.evaluation;
  const metrics = evaluation?.metrics;
  const baseline = evaluation?.baseline_metrics;
  const run = detail.data;
  const list = runs.data?.runs || [];

  return (
    <div>
      <PageHeader
        title="Forecasts & Evaluation"
        description="Versioned, reproducible baselines with time-aware backtesting. Every run records its model version, parameters, data cutoff and input series hash. Uncertainty is an interval derived from backtest residuals — never an unsupported confidence score."
        actions={<Badge tone="blue">{list.filter((run: any) => run.status === "completed").length} completed runs</Badge>}
      />

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
        <div className="space-y-6 xl:col-span-2">
          <Section
            title="Model catalogue"
            description="Candidate baselines are compared against a naive benchmark before added complexity is accepted."
          >
            {models.loading ? <Loading /> : null}
            {models.data ? (
              <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                {models.data.definitions.map((definition: any) => (
                  <div key={definition.id} className="rounded-xl border border-slate-200 p-4">
                    <div className="flex items-center justify-between gap-2">
                      <p className="text-sm font-semibold text-slate-800">{definition.name}</p>
                      <Badge tone="blue">{definition.domain}</Badge>
                    </div>
                    <p className="mt-1 text-xs text-slate-500">{definition.intended_use}</p>
                    <p className="mt-2 text-[11px] text-slate-400">
                      target {definition.target_indicator_code} · {definition.approval_status}
                    </p>
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      {definition.versions.map((version: any) => (
                        <span key={version.id} className="chip">
                          {titleCase(version.family)} v{version.version}
                        </span>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            ) : null}
          </Section>

          <Section
            title="Forecast run detail"
            description={run ? `${run.target_name} · ${run.geography_name || "National"} · ${run.commodity_name || ""}` : "Select a run."}
            actions={run ? <StatusBadge status={run.status} /> : null}
          >
            {detail.loading ? <Loading label="Loading run detail…" /> : null}
            {detail.error ? <ErrorBox message={detail.error} onRetry={detail.reload} /> : null}
            {run ? (
              run.status === "completed" ? (
                <div className="space-y-5">
                  <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
                    <StatCard label="Model family" value={titleCase(run.model_family)} source="Model version" />
                    <StatCard
                      label="MAE"
                      value={metrics?.mae !== undefined ? formatNumber(metrics.mae, 2) : "—"}
                      unit={run.unit_code || ""}
                      source="Backtest"
                      definition="Mean absolute error on the held-out tail of the series."
                    />
                    <StatCard
                      label="RMSE"
                      value={metrics?.rmse !== undefined ? formatNumber(metrics.rmse, 2) : "—"}
                      unit={run.unit_code || ""}
                      source="Backtest"
                      definition="Root mean squared error; used to derive the forecast interval."
                    />
                    <StatCard
                      label="MAPE"
                      value={metrics?.mape !== null && metrics?.mape !== undefined ? formatPct(metrics.mape) : "—"}
                      source="Backtest"
                      definition="Mean absolute percentage error; unstable when actuals are near zero."
                    />
                  </div>

                  <TrendChart
                    data={chartData}
                    ariaLabel="Historical values and forecast with lower and upper bounds"
                    series={[
                      { key: "historical", label: "Historical (input series)", color: "#059669" },
                      { key: "forecast", label: "Forecast", color: "#0284c7" },
                      { key: "lower", label: "Lower bound", color: "#94a3b8", dashed: true },
                      { key: "upper", label: "Upper bound", color: "#94a3b8", dashed: true },
                    ]}
                    unit={run.unit_code}
                    yFormatter={(value) => formatNumber(value, 0)}
                    height={300}
                  />

                  <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                    <div className="rounded-lg border border-slate-200 p-3 text-xs">
                      <p className="label">Run metadata</p>
                      <dl className="mt-2 space-y-1.5">
                        <div className="flex justify-between gap-3"><dt className="text-slate-500">Model version</dt><dd className="font-medium">{run.model_version_id}</dd></div>
                        <div className="flex justify-between gap-3"><dt className="text-slate-500">Data cutoff</dt><dd className="font-medium">{formatDateTime(run.data_cutoff)}</dd></div>
                        <div className="flex justify-between gap-3"><dt className="text-slate-500">Horizon</dt><dd className="font-medium">{run.horizon_months} months</dd></div>
                        <div className="flex justify-between gap-3"><dt className="text-slate-500">Input series hash</dt><dd className="font-mono">{shortHash(run.input_series_hash, 18)}</dd></div>
                        <div className="flex justify-between gap-3"><dt className="text-slate-500">Interval basis</dt><dd className="text-right font-medium">{run.interval_basis}</dd></div>
                      </dl>
                    </div>
                    <div className="rounded-lg border border-slate-200 p-3 text-xs">
                      <p className="label">Selection rationale</p>
                      <p className="mt-2 leading-relaxed text-slate-600">{run.selection_reason}</p>
                      <div className="mt-3 flex items-center gap-2">
                        <Badge tone={evaluation?.beats_baseline ? "green" : "amber"}>
                          {evaluation?.beats_baseline ? "Beats naive baseline" : "Baseline not beaten"}
                        </Badge>
                        <Badge tone="slate">
                          baseline MAE {baseline?.mae !== undefined ? formatNumber(baseline.mae, 2) : "—"}
                        </Badge>
                      </div>
                    </div>
                  </div>

                  <div className="rounded-lg border border-amber-200 bg-amber-50 p-3">
                    <p className="text-xs font-semibold text-amber-800">Limitations</p>
                    <ul className="mt-1 space-y-0.5 text-xs text-amber-700">
                      {run.limitations?.map((item: string) => <li key={item}>• {item}</li>)}
                    </ul>
                  </div>

                  {backtestData.length ? (
                    <div>
                      <p className="mb-2 text-sm font-semibold text-slate-800">Actual vs predicted (holdout)</p>
                      <TrendChart
                        data={backtestData}
                        ariaLabel="Actual versus predicted values on the held-out test period"
                        series={[
                          { key: "actual", label: "Actual", color: "#059669" },
                          { key: "predicted", label: "Predicted", color: "#f59e0b", dashed: true },
                        ]}
                        unit={run.unit_code}
                        yFormatter={(value) => formatNumber(value, 0)}
                        height={220}
                      />
                      <JsonBlock data={evaluation?.candidates} label="Candidate model comparison" />
                    </div>
                  ) : null}

                  <JsonBlock
                    data={{ parameters: run.parameters, input_series: run.input_series }}
                    label="Reproducibility payload (parameters + input series)"
                  />
                </div>
              ) : (
                <div className="space-y-3">
                  <EmptyState
                    title="Forecast withheld"
                    message={run.error_summary || "Insufficient data. A misleading forecast is not published."}
                  />
                  <JsonBlock data={run} label="Run record" />
                </div>
              )
            ) : (
              <EmptyState title="Select a run" message="Choose a forecast run from the list." />
            )}
          </Section>
        </div>

        <div className="space-y-6">
          <Section title="Run a forecast" description="Model analysts and administrators may queue an allow-listed target.">
            {canRun ? (
              <div className="space-y-3">
                <Field label="Target">
                  <select className="input" value={target} onChange={(event) => { setTarget(event.target.value); setModelVersion(""); }}>
                    {TARGETS.map((item) => <option key={item.code} value={item.code}>{item.label}</option>)}
                  </select>
                </Field>
                <Field label="Commodity">
                  <select className="input" value={commodity} onChange={(event) => setCommodity(event.target.value)}>
                    {DEMO_COMMODITIES.map((item) => <option key={item.code} value={item.code}>{item.name}</option>)}
                  </select>
                </Field>
                <Field label="Geography">
                  <select className="input" value={geography} onChange={(event) => setGeography(event.target.value)}>
                    <option value="">National</option>
                    {(refs.data?.districts || []).map((item: any) => (
                      <option key={item.code} value={item.code}>{item.name}</option>
                    ))}
                  </select>
                </Field>
                <div className="grid grid-cols-2 gap-3">
                  <Field label="Horizon (months)">
                    <input
                      className="input"
                      type="number"
                      min={1}
                      max={24}
                      value={horizon}
                      onChange={(event) => setHorizon(Number(event.target.value))}
                    />
                  </Field>
                  <Field label="Model version">
                    <select className="input" value={modelVersion} onChange={(event) => setModelVersion(event.target.value)}>
                      <option value="">Auto-select</option>
                      {versionsForTarget.map((version: any) => (
                        <option key={version.id} value={version.id}>
                          {titleCase(version.family)} v{version.version}
                        </option>
                      ))}
                    </select>
                  </Field>
                </div>
                {runError ? <p className="rounded-lg bg-rose-50 px-3 py-2 text-xs text-rose-700 ring-1 ring-rose-200">{runError}</p> : null}
                {runSuccess ? <p className="rounded-lg bg-brand-50 px-3 py-2 text-xs text-brand-700 ring-1 ring-brand-200">{runSuccess}</p> : null}
                <button type="button" className="btn-primary w-full" onClick={() => void submitForecast()} disabled={running}>
                  {running ? "Running forecast…" : "Queue forecast run"}
                </button>
                <p className="text-[11px] leading-relaxed text-slate-400">
                  Runs are executed synchronously for the MVP. The forecast is stored with its data
                  cutoff, model version and input series hash for reproducibility.
                </p>
              </div>
            ) : (
              <EmptyState title="Read-only role" message={`Your role (${user?.role_label}) can view forecasts but not run them.`} />
            )}
          </Section>

          <Section title="Forecast runs" description="Newest first. Select a run to inspect evaluation and reproducibility.">
            <div className="space-y-2">
              {list.map((item: any) => (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setSelectedRunId(item.id)}
                  className={`w-full rounded-lg border px-3 py-2 text-left transition ${
                    selectedRunId === item.id ? "border-brand-400 bg-brand-50/60" : "border-slate-200 hover:border-slate-300"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <p className="text-xs font-semibold text-slate-700">{item.target_name}</p>
                    <StatusBadge status={item.status} />
                  </div>
                  <p className="mt-0.5 text-[11px] text-slate-500">
                    {item.geography_name} · {item.model_family || "—"} · {item.horizon_months}m
                  </p>
                  <p className="text-[11px] text-slate-400">
                    cutoff {formatDateTime(item.data_cutoff)} · MAE {item.evaluation?.metrics?.mae ?? "—"}
                  </p>
                </button>
              ))}
            </div>
          </Section>

          <Section title="Evaluation policy" description="How model quality is judged.">
            <CaveatList
              caveats={[
                "Time-aware holdout split; no random train/test split for temporal data.",
                "Candidate models must beat the naive baseline before added complexity is accepted.",
                "Point forecasts are published with an interval from backtest RMSE, not a confidence percentage.",
                "Failed or insufficient-data runs are recorded and do not publish a forecast.",
              ]}
            />
          </Section>
        </div>
      </div>
    </div>
  );
}
