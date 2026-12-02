import { useState } from "react";
import { Link } from "react-router-dom";
import { TrendChart } from "../components/Charts";
import {
  Badge,
  CaveatList,
  EmptyState,
  ErrorBox,
  Field,
  FilterBar,
  HumanReviewNote,
  JsonBlock,
  Loading,
  PageHeader,
  RiskBadge,
  Section,
  SourceLine,
  StatCard,
  StatusBadge,
} from "../components/ui";
import { DEMO_COMMODITIES, formatNumber, formatPct, formatSigned, groupMean, groupSum } from "../lib/format";
import { useApi } from "../lib/useApi";

function productionTrend(rows: any[]) {
  const map = new Map<string, { period: string; actual?: number; projected?: number }>();
  rows
    .filter((row) => row.indicator_code === "PRODUCTION_TONNES")
    .forEach((row) => {
      const entry: { period: string; actual?: number; projected?: number } =
        map.get(row.observation_period) || { period: row.observation_period };
      if (row.status_type === "actual") entry.actual = (entry.actual || 0) + Number(row.value);
      else if (row.status_type === "projected") entry.projected = (entry.projected || 0) + Number(row.value);
      map.set(row.observation_period, entry);
    });
  return [...map.values()].sort((a, b) => a.period.localeCompare(b.period));
}

export function FarmChainPage() {
  const [commodity, setCommodity] = useState("MAIZE");
  const [district, setDistrict] = useState("");
  const [statusType, setStatusType] = useState("");

  const queryDistrict = district ? `&geography_id=${district}` : "";
  const refs = useApi<any>("/reference/catalogue");
  const production = useApi<any>(
    `/farmchain/production?commodity_id=${commodity}${queryDistrict}${statusType ? `&status_type=${statusType}` : ""}`
  );
  const weather = useApi<any>(`/farmchain/weather?${district ? `geography_id=${district}` : ""}`);
  const storage = useApi<any>(`/farmchain/storage${district ? `?geography_id=${district}` : ""}`);
  const food = useApi<any>(`/farmchain/food-security?commodity_id=${commodity}`);
  const balance = useApi<any>(`/farmchain/surplus-deficit?commodity_id=${commodity}${queryDistrict}`);
  const recommendations = useApi<any>(`/farmchain/recommendations?commodity_id=${commodity}`);
  const forecasts = useApi<any>(`/farmchain/forecasts?commodity_id=${commodity}`);

  const productionRows = production.data?.series || [];
  const trend = productionTrend(productionRows);
  const weatherRows = (weather.data?.series || []).filter((row: any) => row.indicator_code === "RAINFALL_MM");
  const rainfallTrend = groupMean(
    weatherRows.map((row: any) => ({ period: row.observation_period, value: Number(row.value) }))
  );

  return (
    <div>
      <PageHeader
        title="FarmChain Intelligence"
        description="Agricultural and food-security intelligence built on curated observations. Actual, projected and forecast values are kept distinct; district outputs respect source resolution."
        actions={
          <Link to="/forecasts" className="btn-ghost no-print">
            Harvest forecast
          </Link>
        }
      />

      <FilterBar>
        <Field label="Commodity" className="w-44">
          <select className="input" value={commodity} onChange={(event) => setCommodity(event.target.value)}>
            {DEMO_COMMODITIES.map((item) => (
              <option key={item.code} value={item.code}>{item.name}</option>
            ))}
          </select>
        </Field>
        <Field label="District" className="w-52">
          <select className="input" value={district} onChange={(event) => setDistrict(event.target.value)}>
            <option value="">All districts</option>
            {(refs.data?.districts || []).map((item: any) => (
              <option key={item.code} value={item.code}>{item.name}</option>
            ))}
          </select>
        </Field>
        <Field label="Value state" className="w-44">
          <select className="input" value={statusType} onChange={(event) => setStatusType(event.target.value)}>
            <option value="">All states</option>
            <option value="actual">Actual</option>
            <option value="projected">Projected</option>
          </select>
        </Field>
        <p className="pb-2 text-xs text-slate-500">
          Filters apply to production, weather and supply-balance panels.
        </p>
      </FilterBar>

      {production.loading ? <Loading /> : null}
      {production.error ? <ErrorBox message={production.error} onRetry={production.reload} /> : null}

      {production.data ? (
        <div className="space-y-6">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard
              label="Production in selection"
              value={formatNumber(production.data.totals?.production_tonnes, 0)}
              unit="tonnes"
              period={production.data.meta?.latest_observation_period}
              source="FarmChain"
              definition="Sum of production observations in the current selection."
            />
            <StatCard
              label="Planted area"
              value={formatNumber(production.data.totals?.area_ha, 0)}
              unit="ha"
              period={production.data.meta?.latest_observation_period}
              source="FarmChain"
              definition="Sum of area observations in the current selection."
            />
            <StatCard
              label="Mean yield"
              value={formatNumber(production.data.totals?.mean_yield_t_ha, 2)}
              unit="t/ha"
              period={production.data.meta?.latest_observation_period}
              source="Derived"
              definition="Yield computed as production_tonnes / area_ha per observation."
            />
            <StatCard
              label="Freshness"
              value={production.data.meta?.staleness_days ?? "—"}
              unit="days since latest"
              period={production.data.meta?.latest_observation_period}
              source={production.data.meta?.sources?.join(", ")}
              definition="Elapsed days since the latest accepted observation period."
            />
          </div>

          <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
            <Section
              title="Production trend"
              description={`${production.data.notes?.[0] || ""} Sum of district production per month in the selection.`}
              actions={
                <div className="flex gap-1.5">
                  <Badge tone="green">Actual</Badge>
                  <Badge tone="blue">Projected</Badge>
                </div>
              }
            >
              {trend.length ? (
                <TrendChart
                  data={trend}
                  ariaLabel="Production trend over time, actual versus projected, in tonnes"
                  series={[
                    { key: "actual", label: "Actual", color: "#059669" },
                    { key: "projected", label: "Projected", color: "#0284c7", dashed: true },
                  ]}
                  unit="t"
                  yFormatter={(value) => formatNumber(value, 0)}
                />
              ) : (
                <EmptyState title="No production data" message="No production observations match the current filters." />
              )}
              <SourceLine
                source={production.data.meta?.sources?.join(", ")}
                period={production.data.meta?.latest_observation_period}
                staleness={production.data.meta?.staleness_days}
              />
            </Section>

            <Section
              title="Rainfall"
              description="Monthly rainfall by source-supported geography. Rainfall is an observation, not a production estimate."
            >
              {rainfallTrend.length ? (
                <TrendChart
                  data={rainfallTrend}
                  ariaLabel="Monthly rainfall trend in millimetres"
                  series={[{ key: "value", label: "Mean rainfall", color: "#0ea5e9" }]}
                  unit="mm"
                  yFormatter={(value) => formatNumber(value, 0)}
                />
              ) : (
                <EmptyState title="No weather data" message="No rainfall observations match the current filters." />
              )}
              <SourceLine
                source={weather.data?.meta?.sources?.join(", ")}
                period={weather.data?.meta?.latest_observation_period}
                staleness={weather.data?.meta?.staleness_days}
              />
            </Section>
          </div>

          <Section
            title="Food-security risk signals"
            description={food.data?.methodology_note || "Component indicators only."}
            actions={<Badge tone="amber">Composite index not published</Badge>}
          >
            {food.loading ? <Loading label="Computing risk components…" /> : null}
            {food.data ? (
              <>
                <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-3">
                  {food.data.signals.map((signal: any) => (
                    <div key={signal.geography_id} className="rounded-lg border border-slate-200 p-3">
                      <div className="flex items-center justify-between gap-2">
                        <p className="text-sm font-semibold text-slate-800">{signal.geography_name}</p>
                        <RiskBadge level={signal.risk_level} />
                      </div>
                      {signal.risk_level === "insufficient_data" ? (
                        <p className="mt-2 text-xs text-slate-500">
                          Missing inputs: {signal.missing_inputs?.join(", ")}
                        </p>
                      ) : (
                        <>
                          <p className="mt-2 text-xs text-slate-600">
                            Supply coverage: <span className="font-semibold">{signal.components?.supply_coverage_ratio}</span>
                          </p>
                          <p className="text-xs text-slate-600">
                            Rainfall anomaly:{" "}
                            <span className="font-semibold">{formatPct(signal.components?.rainfall_anomaly_pct)}</span>
                          </p>
                          <p className="mt-1 text-[11px] text-slate-400">{signal.reasons?.join("; ")}</p>
                          <JsonBlock data={signal.inputs} label="Component inputs" />
                        </>
                      )}
                    </div>
                  ))}
                </div>
                <p className="mt-3 text-xs text-slate-500">{food.data.rule_basis}</p>
              </>
            ) : null}
          </Section>

          <Section
            title="Supply–demand balance"
            description={balance.data?.rule_basis || "Rolling 12-month balance with suppress-when-missing rules."}
            actions={<Badge tone="slate">Formula disclosed</Badge>}
          >
            {balance.loading ? <Loading /> : null}
            {balance.data ? (
              <div className="overflow-x-auto">
                <table className="w-full min-w-[860px]">
                  <thead>
                    <tr className="border-b border-slate-200">
                      <th scope="col" className="th">District</th>
                      <th scope="col" className="th">Status</th>
                      <th scope="col" className="th">Balance (t)</th>
                      <th scope="col" className="th">Coverage ratio</th>
                      <th scope="col" className="th">Production input</th>
                      <th scope="col" className="th">Demand input</th>
                    </tr>
                  </thead>
                  <tbody>
                    {[...(balance.data.rows || [])]
                      .sort((a: any, b: any) => (a.balance_tonnes ?? 0) - (b.balance_tonnes ?? 0))
                      .map((row: any) => (
                        <tr key={row.geography_id} className="border-b border-slate-100 last:border-0">
                          <td className="td font-medium text-slate-800">{row.geography_name}</td>
                          <td className="td"><StatusBadge status={row.status} /></td>
                          <td className={`td font-semibold ${row.balance_tonnes < 0 ? "text-rose-600" : "text-brand-700"}`}>
                            {row.balance_tonnes === null ? "—" : formatSigned(row.balance_tonnes, 0)}
                          </td>
                          <td className="td">{row.supply_coverage_ratio ?? "—"}</td>
                          <td className="td">
                            {row.inputs?.production?.value !== undefined ? (
                              <>
                                <p className="font-medium">{formatNumber(row.inputs.production.value, 0)} t</p>
                                <p className="text-[11px] text-slate-400">{row.inputs.production.window}</p>
                                <p className="text-[11px] text-slate-400">{row.inputs.production.source}</p>
                              </>
                            ) : "—"}
                          </td>
                          <td className="td">
                            {row.inputs?.demand?.value !== undefined ? (
                              <>
                                <p className="font-medium">{formatNumber(row.inputs.demand.value, 0)} t</p>
                                <p className="text-[11px] text-slate-400">{row.inputs.demand.window}</p>
                                <p className="text-[11px] text-slate-400">{row.inputs.demand.source}</p>
                              </>
                            ) : "—"}
                          </td>
                        </tr>
                      ))}
                  </tbody>
                </table>
                <p className="mt-3 text-xs text-slate-500">
                  {balance.data.rows?.[0]?.limitations}
                </p>
              </div>
            ) : null}
          </Section>

          <Section
            title="Distribution decision support"
            description="Evidence-linked options for human review. ZEIN does not move commodities or issue operational instructions."
            actions={<Badge tone="purple">Human review</Badge>}
          >
            {recommendations.loading ? <Loading label="Building options…" /> : null}
            {recommendations.data ? (
              recommendations.data.options?.length ? (
                <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
                  {recommendations.data.options.map((option: any) => (
                    <div key={option.id} className="rounded-xl border border-violet-200 bg-violet-50/40 p-4">
                      <p className="text-sm font-semibold text-ink-950">{option.title}</p>
                      <p className="mt-1 text-xs text-slate-600">{option.problem}</p>
                      <div className="mt-3 space-y-1.5">
                        {option.proposed_options.map((allocation: any, index: number) => (
                          <div key={index} className="flex items-center justify-between rounded-lg bg-white px-3 py-2 text-xs">
                            <span className="text-slate-600">
                              From {allocation.from_geography_name}
                              {allocation.same_province ? <span className="ml-1 text-brand-700">· same province</span> : null}
                            </span>
                            <span className="font-semibold text-slate-800">{formatNumber(allocation.quantity_tonnes, 0)} t</span>
                          </div>
                        ))}
                      </div>
                      <div className="mt-3">
                        <p className="text-[11px] font-semibold uppercase tracking-wide text-violet-700">Constraints not modelled</p>
                        <div className="mt-1 flex flex-wrap gap-1.5">
                          {option.constraints_missing.map((item: string) => (
                            <span key={item} className="chip bg-white">{item}</span>
                          ))}
                        </div>
                      </div>
                      <div className="mt-3">
                        <HumanReviewNote>{option.limitations}</HumanReviewNote>
                      </div>
                      <JsonBlock data={option} label="Full option evidence" />
                    </div>
                  ))}
                </div>
              ) : (
                <EmptyState title="No supportable option" message={recommendations.data.message || "No reallocation is supportable with current inputs."} />
              )
            ) : null}
          </Section>

          <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
            <Section className="xl:col-span-2" title="Forecast reference" description="Latest versioned harvest/output forecast from the shared Forecasting Engine.">
              {forecasts.data?.available ? (
                <div className="space-y-2">
                  {forecasts.data.runs.map((run: any) => (
                    <div key={run.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 px-3 py-2">
                      <div>
                        <p className="text-sm font-semibold text-slate-800">{run.target_name}</p>
                        <p className="text-xs text-slate-500">
                          {run.model_family} · cutoff {run.data_cutoff} · {run.horizon_months} months
                        </p>
                      </div>
                      <Link to="/forecasts" className="link text-xs">Open forecast →</Link>
                    </div>
                  ))}
                </div>
              ) : (
                <EmptyState title="No forecast available" message="Run a forecast job from the Forecasts page." />
              )}
            </Section>

            <Section title="Storage" description="Shown only where a permitted storage dataset exists.">
              {storage.data?.available ? (
                <p className="text-sm text-slate-600">Storage observations available.</p>
              ) : (
                <EmptyState
                  title="Not available"
                  message={storage.data?.message || "No permitted storage dataset has been integrated."}
                />
              )}
            </Section>
          </div>

          <Section title="Data quality and caveats" description="What the selection does and does not support.">
            <CaveatList
              caveats={[
                "Actual, projected and forecast values are different states and are never merged.",
                "Yield is derived and inherits the limitations of production and area inputs.",
                "District outputs are shown only at source-supported resolution; no downscaling is applied.",
                "Composite food-security scores are withheld until an approved methodology exists.",
              ]}
            />
            <div className="mt-3 flex flex-wrap gap-2">
              {Object.entries(production.data.status_breakdown || {}).map(([status, count]) => (
                <Badge key={status} tone={status === "actual" ? "green" : status === "projected" ? "blue" : "amber"}>
                  {status}: {count as number}
                </Badge>
              ))}
            </div>
            <SourceLine
              source={production.data.meta?.sources?.join(", ")}
              period={production.data.meta?.latest_observation_period}
              staleness={production.data.meta?.staleness_days}
              quality={`${production.data.meta?.observation_count} observations`}
            />
          </Section>
        </div>
      ) : null}
    </div>
  );
}
