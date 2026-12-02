import { useState } from "react";
import { Link } from "react-router-dom";
import { TrendChart } from "../components/Charts";
import { ZambiaMap } from "../components/ZambiaMap";
import {
  Badge,
  Card,
  EmptyState,
  FreshnessStrip,
  FilterBar,
  Field,
  Loading,
  ErrorBox,
  PageHeader,
  RiskBadge,
  Section,
  SeverityBadge,
  StatCard,
} from "../components/ui";
import { DEMO_COMMODITIES, formatDate, formatNumber, formatPct, formatSigned } from "../lib/format";
import { useApi } from "../lib/useApi";

function indicatorValue(indicator: any) {
  if (indicator.value === null || indicator.value === undefined) return "—";
  if (indicator.unit === "%") return formatPct(indicator.value, 1);
  if (indicator.unit === "ZMW/kg") return formatNumber(indicator.value, 2);
  if (typeof indicator.value === "number") return formatNumber(indicator.value, 0);
  return String(indicator.value);
}

export function OverviewPage() {
  const [commodity, setCommodity] = useState("MAIZE");
  const { data, loading, error, reload } = useApi<any>(`/dashboard/overview?commodity_id=${commodity}`);

  return (
    <div>
      <PageHeader
        title="National Agriculture & Market Overview"
        description="One integrated workflow across data governance, FarmChain, MarketPulse, the Economic Relationship Engine and forecasts. Every figure carries a source, period and freshness."
        actions={
          <>
            <Link to="/data-integration" className="btn-ghost no-print">
              Data integration
            </Link>
            <Link to="/forecasts" className="btn-primary no-print">
              Forecasts
            </Link>
          </>
        }
      />

      <FilterBar>
        <Field label="Commodity" className="w-52">
          <select className="input" value={commodity} onChange={(event) => setCommodity(event.target.value)}>
            {DEMO_COMMODITIES.map((item) => (
              <option key={item.code} value={item.code}>
                {item.name}
              </option>
            ))}
          </select>
        </Field>
        <p className="pb-2 text-xs text-slate-500">
          Filters apply to the panels that support commodity scope. Freshness and governance panels are global.
        </p>
      </FilterBar>

      {loading ? <Loading /> : null}
      {error ? <ErrorBox message={error} onRetry={reload} /> : null}

      {data ? (
        <div className="space-y-6">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
            {data.executive_indicators.map((indicator: any) => (
              <StatCard
                key={indicator.key}
                label={indicator.label}
                value={indicatorValue(indicator)}
                unit={indicator.unit}
                period={indicator.period}
                source={`${indicator.source} · demonstration indicator`}
                definition={indicator.definition}
              />
            ))}
          </div>

          <Section
            title="Data freshness by source"
            description="Last successful updates and staleness. Stale or missing sources remain visible rather than silently treated as current."
            actions={<Badge tone="green">{data.data_freshness.summary.current} fresh</Badge>}
          >
            <FreshnessStrip datasets={data.data_freshness.datasets} />
          </Section>

          <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
            <Section
              className="xl:col-span-2"
              title="District supply and food-security signals"
              description="Source-supported district points. Bubble colour reflects the component risk signal; size reflects the absolute supply balance."
            >
              <ZambiaMap points={data.map.points} />
              <div className="mt-3 flex flex-wrap items-center gap-3 text-xs text-slate-500">
                <span className="flex items-center gap-1.5">
                  <span aria-hidden className="h-2.5 w-2.5 rounded-full bg-rose-600" /> High risk
                </span>
                <span className="flex items-center gap-1.5">
                  <span aria-hidden className="h-2.5 w-2.5 rounded-full bg-amber-500" /> Medium risk
                </span>
                <span className="flex items-center gap-1.5">
                  <span aria-hidden className="h-2.5 w-2.5 rounded-full bg-brand-600" /> Low risk
                </span>
                <span className="text-slate-400">{data.map.resolution_note}</span>
              </div>
            </Section>

            <div className="space-y-6">
              <Section
                title="Cross-sector relationship chain"
                description="Association, not causation. Evidence and limitations are attached to each link."
                actions={<Link to="/relationships" className="link text-xs">Explore</Link>}
              >
                <p className="text-sm text-slate-600">{data.relationships.narrative}</p>
                <div className="mt-3 space-y-2">
                  {data.relationships.links.map((link: any) => (
                    <div key={link.code} className="rounded-lg border border-slate-200 px-3 py-2">
                      <div className="flex items-center justify-between gap-2">
                        <p className="text-xs font-semibold text-slate-700">{link.name}</p>
                        {link.evaluation_status === "evaluated" ? (
                          <Badge tone={link.summary.weighted_correlation >= 0 ? "green" : "blue"}>
                            r {link.summary.weighted_correlation > 0 ? "+" : ""}
                            {link.summary.weighted_correlation?.toFixed(2)}
                          </Badge>
                        ) : (
                          <Badge tone="slate">not evaluated</Badge>
                        )}
                      </div>
                      <p className="mt-0.5 text-[11px] text-slate-400">
                        lag {link.lag_months}m · {link.summary?.strength || link.evaluation_status}
                      </p>
                    </div>
                  ))}
                </div>
                <p className="mt-3 rounded-md bg-amber-50 px-2.5 py-1.5 text-[11px] text-amber-700">
                  Chain index {data.relationships.chain?.chain_strength_index}. Descriptive association only — not a causal effect.
                </p>
              </Section>

              <Section
                title="Forecast signals"
                description="Versioned model output with data cutoff and backtest comparison."
                actions={<Link to="/forecasts" className="link text-xs">Details</Link>}
              >
                {data.forecasts.length ? (
                  <div className="space-y-2">
                    {data.forecasts.map((forecast: any) => (
                      <div key={forecast.forecast_run_id} className="rounded-lg border border-slate-200 px-3 py-2">
                        <div className="flex items-center justify-between gap-2">
                          <p className="text-xs font-semibold text-slate-700">{forecast.target}</p>
                          <Badge tone="blue">{forecast.model_family}</Badge>
                        </div>
                        <p className="mt-0.5 text-[11px] text-slate-500">
                          {formatNumber(forecast.first_value, 0)} → {formatNumber(forecast.last_value, 0)}{" "}
                          {forecast.unit_code} · {forecast.first_period} to {forecast.last_period}
                        </p>
                        <p className="text-[11px] text-slate-400">
                          MAE {formatNumber(forecast.evaluation?.mae, 0)} vs baseline{" "}
                          {formatNumber(forecast.evaluation?.baseline_mae, 0)}
                        </p>
                      </div>
                    ))}
                  </div>
                ) : (
                  <EmptyState title="No completed forecast" message="Run a forecast job from the Forecasts page." />
                )}
              </Section>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
            <Section title="Production trend" description={data.trends.production.basis}>
              <TrendChart
                data={data.trends.production.points}
                ariaLabel="Actual national production trend in tonnes"
                series={[{ key: "value", label: "Actual production", color: "#059669" }]}
                unit="t"
                yFormatter={(value) => formatNumber(value, 0)}
              />
            </Section>
            <Section title="Price trend" description={data.trends.prices.basis}>
              <TrendChart
                data={data.trends.prices.points}
                ariaLabel="Average market price trend in Zambian kwacha per kilogram"
                series={[{ key: "value", label: "Average market price", color: "#0284c7" }]}
                unit="ZMW/kg"
                yFormatter={(value) => value.toFixed(1)}
              />
            </Section>
          </div>

          <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
            <Section className="xl:col-span-2" title="Latest market prices" description={data.market.comparability?.note}>
              <div className="overflow-x-auto">
                <table className="w-full min-w-[520px]">
                  <thead>
                    <tr className="border-b border-slate-200">
                      <th scope="col" className="th">Market</th>
                      <th scope="col" className="th">Commodity</th>
                      <th scope="col" className="th">Latest price</th>
                      <th scope="col" className="th">Unit</th>
                      <th scope="col" className="th">Period</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.market.latest_prices.slice(0, 6).map((row: any) => (
                      <tr key={`${row.market_id}-${row.commodity_id}`} className="border-b border-slate-100 last:border-0">
                        <td className="td font-medium text-slate-800">{row.market_name}</td>
                        <td className="td">{row.commodity_name}</td>
                        <td className="td font-semibold">{formatNumber(row.value, 2)}</td>
                        <td className="td">{row.unit_code}</td>
                        <td className="td text-slate-500">{row.observation_period}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Section>

            <Section title="Food-security signals" description="Component indicators only. No composite index is published.">
              {data.food_security.risk_districts.length ? (
                <div className="space-y-2">
                  {data.food_security.risk_districts.slice(0, 6).map((signal: any) => (
                    <div key={signal.geography_id} className="rounded-lg border border-slate-200 px-3 py-2">
                      <div className="flex items-center justify-between gap-2">
                        <p className="text-xs font-semibold text-slate-700">{signal.geography_name}</p>
                        <RiskBadge level={signal.risk_level} />
                      </div>
                      <p className="mt-1 text-[11px] text-slate-500">
                        Coverage {signal.components.supply_coverage_ratio} · Rainfall anomaly{" "}
                        {formatPct(signal.components.rainfall_anomaly_pct)}
                      </p>
                      <p className="text-[11px] text-slate-400">{signal.reasons.join("; ")}</p>
                    </div>
                  ))}
                  <Link to="/farmchain" className="link text-xs">
                    Open FarmChain →
                  </Link>
                </div>
              ) : (
                <EmptyState title="No risk signals" message="All districts are within the current component thresholds." />
              )}
            </Section>
          </div>

          <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
            <Section
              className="xl:col-span-2"
              title="Active alerts"
              description="Stale sources, risk signals and price movements requiring review."
              actions={<Link to="/alerts" className="link text-xs">All alerts</Link>}
            >
              {data.alerts.alerts.length ? (
                <div className="space-y-2">
                  {data.alerts.alerts.slice(0, 5).map((alert: any) => (
                    <div key={alert.id} className="flex items-start justify-between gap-3 rounded-lg border border-slate-200 px-3 py-2">
                      <div>
                        <p className="text-xs font-semibold text-slate-700">{alert.title}</p>
                        <p className="text-[11px] text-slate-500">{alert.message}</p>
                      </div>
                      <SeverityBadge severity={alert.severity} />
                    </div>
                  ))}
                </div>
              ) : (
                <EmptyState title="No alerts" message="No material alerts at this time." />
              )}
            </Section>

            <Card className="card-pad">
              <p className="label">Data quality</p>
              <dl className="mt-3 space-y-2 text-sm">
                <div className="flex items-center justify-between">
                  <dt className="text-slate-500">Curated observations</dt>
                  <dd className="font-semibold">{formatNumber(data.data_quality.observations, 0)}</dd>
                </div>
                <div className="flex items-center justify-between">
                  <dt className="text-slate-500">Ingestion jobs</dt>
                  <dd className="font-semibold">{data.data_quality.ingestion_jobs}</dd>
                </div>
                <div className="flex items-center justify-between">
                  <dt className="text-slate-500">Failed jobs</dt>
                  <dd className="font-semibold">{data.data_quality.failed_jobs}</dd>
                </div>
                <div className="flex items-center justify-between">
                  <dt className="text-slate-500">Open quality issues</dt>
                  <dd className="font-semibold">{data.data_quality.open_quality_issues}</dd>
                </div>
              </dl>
              <p className="mt-4 text-[11px] leading-relaxed text-slate-400">
                Generated {formatDate(data.generated_at)}. {data.demo_disclaimer}
              </p>
            </Card>
          </div>
        </div>
      ) : null}
    </div>
  );
}
