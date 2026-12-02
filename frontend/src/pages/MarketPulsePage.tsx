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
  JsonBlock,
  Loading,
  PageHeader,
  Section,
  SourceLine,
  StatCard,
  StatusBadge,
} from "../components/ui";
import { DEMO_COMMODITIES, formatNumber, formatPct, formatSigned, groupMean } from "../lib/format";
import { useApi } from "../lib/useApi";

export function MarketPulsePage() {
  const [commodity, setCommodity] = useState("MAIZE");
  const [market, setMarket] = useState("");
  const [district, setDistrict] = useState("");

  const refs = useApi<any>("/reference/catalogue");
  const priceQuery = `commodity_id=${commodity}${market ? `&market_id=${market}` : ""}${district ? `&geography_id=${district}` : ""}`;
  const prices = useApi<any>(`/marketpulse/prices?${priceQuery}`);
  const comparison = useApi<any>(`/marketpulse/comparison?commodity_id=${commodity}`);
  const availability = useApi<any>(
    `/marketpulse/availability?commodity_id=${commodity}${market ? `&market_id=${market}` : ""}${district ? `&geography_id=${district}` : ""}`
  );
  const demand = useApi<any>(`/marketpulse/demand?commodity_id=${commodity}${district ? `&geography_id=${district}` : ""}`);
  const opportunities = useApi<any>(`/marketpulse/opportunities?commodity_id=${commodity}`);
  const forecasts = useApi<any>(`/marketpulse/forecasts?commodity_id=${commodity}`);

  const priceTrend = groupMean(
    (prices.data?.series || []).map((row: any) => ({ period: row.observation_period, value: Number(row.value) }))
  );
  const availabilityTrend = groupMean(
    (availability.data?.series || []).map((row: any) => ({ period: row.observation_period, value: Number(row.value) }))
  );
  const demandTrend = groupMean(
    (demand.data?.series || []).map((row: any) => ({ period: row.observation_period, value: Number(row.value) }))
  );

  const supplyDemandMap = new Map<string, { period: string; availability?: number; demand?: number }>();
  availabilityTrend.forEach((row) => {
    supplyDemandMap.set(row.period, { ...(supplyDemandMap.get(row.period) || { period: row.period }), availability: row.value });
  });
  demandTrend.forEach((row) => {
    supplyDemandMap.set(row.period, { ...(supplyDemandMap.get(row.period) || { period: row.period }), demand: row.value });
  });
  const supplyDemand = [...supplyDemandMap.values()].sort((a, b) => a.period.localeCompare(b.period));

  const latestRows = prices.data?.latest || [];
  const latestAverage = latestRows.length
    ? latestRows.reduce((sum: number, row: any) => sum + Number(row.value), 0) / latestRows.length
    : null;
  const changes = prices.data?.changes || [];
  const averageChange = changes.length
    ? changes.reduce((sum: number, item: any) => sum + Number(item.change_pct_last_3_periods || 0), 0) / changes.length
    : null;

  return (
    <div>
      <PageHeader
        title="MarketPulse Intelligence"
        description="Commodity market intelligence from curated price, availability and demand observations. Comparisons are only made between like-for-like units and currencies."
        actions={<Link to="/forecasts" className="btn-ghost no-print">Price forecast</Link>}
      />

      <FilterBar>
        <Field label="Commodity" className="w-44">
          <select className="input" value={commodity} onChange={(event) => setCommodity(event.target.value)}>
            {DEMO_COMMODITIES.map((item) => (
              <option key={item.code} value={item.code}>{item.name}</option>
            ))}
          </select>
        </Field>
        <Field label="Market" className="w-56">
          <select className="input" value={market} onChange={(event) => setMarket(event.target.value)}>
            <option value="">All markets</option>
            {(refs.data?.markets || []).map((item: any) => (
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
        <p className="pb-2 text-xs text-slate-500">Prices are retail observations. No currency conversion is applied.</p>
      </FilterBar>

      {prices.loading ? <Loading /> : null}
      {prices.error ? <ErrorBox message={prices.error} onRetry={prices.reload} /> : null}

      {prices.data ? (
        <div className="space-y-6">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard
              label="Latest average price"
              value={latestAverage === null ? "—" : formatNumber(latestAverage, 2)}
              unit="ZMW/kg"
              period={prices.data.meta?.latest_observation_period}
              source="MarketPulse"
              definition="Mean of the latest retail price observation per market in the selection."
            />
            <StatCard
              label="Average 3-period change"
              value={averageChange === null ? "—" : formatPct(averageChange)}
              period={prices.data.meta?.latest_observation_period}
              source="MarketPulse"
              definition="Mean three-period percentage change across markets in the selection."
            />
            <StatCard
              label="Markets reporting"
              value={latestRows.length}
              unit="markets"
              period={prices.data.meta?.latest_observation_period}
              source="MarketPulse"
              definition="Markets with at least one accepted price observation."
            />
            <StatCard
              label="Comparable units"
              value={prices.data.comparability?.units_found?.join(", ") || "—"}
              period={null}
              source={prices.data.comparability?.comparable ? "Comparable" : "Normalisation required"}
              definition={prices.data.comparability?.note}
            />
          </div>

          <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
            <Section className="xl:col-span-2" title="Price trend" description="Mean retail price per month in the selection. No implicit resampling between source frequencies.">
              {priceTrend.length ? (
                <TrendChart
                  data={priceTrend}
                  ariaLabel="Average retail price trend in Zambian kwacha per kilogram"
                  series={[{ key: "value", label: "Average price", color: "#0284c7" }]}
                  unit="ZMW/kg"
                  yFormatter={(value) => value.toFixed(1)}
                />
              ) : (
                <EmptyState title="No price data" message="No price observations match the current filters." />
              )}
              <SourceLine
                source={prices.data.meta?.sources?.join(", ")}
                period={prices.data.meta?.latest_observation_period}
                staleness={prices.data.meta?.staleness_days}
              />
            </Section>

            <Section title="Latest prices" description="Each price preserves market, commodity, date, unit and currency.">
              <div className="space-y-2">
                {latestRows.map((row: any) => (
                  <div key={`${row.market_id}-${row.commodity_id}`} className="flex items-center justify-between rounded-lg border border-slate-200 px-3 py-2">
                    <div>
                      <p className="text-xs font-semibold text-slate-700">{row.market_name}</p>
                      <p className="text-[11px] text-slate-400">{row.observation_period} · {row.currency}</p>
                    </div>
                    <div className="text-right">
                      <p className="text-sm font-bold text-slate-800">{formatNumber(row.value, 2)}</p>
                      <p className="text-[10px] text-slate-400">{row.unit_code}</p>
                    </div>
                  </div>
                ))}
              </div>
            </Section>
          </div>

          <Section
            title="Market comparison"
            description={comparison.data?.comparability?.normalisation_note || "Only comparable units are shown together."}
            actions={
              <Badge tone={comparison.data?.comparability?.comparable ? "green" : "amber"}>
                {comparison.data?.comparability?.comparable ? "Comparable" : "Normalisation required"}
              </Badge>
            }
          >
            {comparison.loading ? <Loading /> : null}
            {comparison.data ? (
              <div className="overflow-x-auto">
                <table className="w-full min-w-[640px]">
                  <thead>
                    <tr className="border-b border-slate-200">
                      <th scope="col" className="th">Market</th>
                      <th scope="col" className="th">Commodity</th>
                      <th scope="col" className="th">Latest price</th>
                      <th scope="col" className="th">Unit</th>
                      <th scope="col" className="th">Currency</th>
                      <th scope="col" className="th">Period</th>
                    </tr>
                  </thead>
                  <tbody>
                    {comparison.data.rows.map((row: any) => (
                      <tr key={row.market_id} className="border-b border-slate-100 last:border-0">
                        <td className="td font-medium text-slate-800">{row.market_name}</td>
                        <td className="td">{row.commodity_name}</td>
                        <td className="td font-semibold">{formatNumber(row.value, 2)}</td>
                        <td className="td">{row.unit_code}</td>
                        <td className="td">{row.currency}</td>
                        <td className="td text-slate-500">{row.observation_period}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : null}
          </Section>

          <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
            <Section title="Availability vs demand" description="Both series are tonnes. Availability is market-level; demand is an estimate by district.">
              {supplyDemand.length ? (
                <TrendChart
                  data={supplyDemand}
                  ariaLabel="Market availability versus estimated district demand in tonnes"
                  series={[
                    { key: "availability", label: "Mean market availability", color: "#059669" },
                    { key: "demand", label: "Mean district demand", color: "#f59e0b", dashed: true },
                  ]}
                  unit="t"
                  yFormatter={(value) => formatNumber(value, 0)}
                />
              ) : (
                <EmptyState title="No supply/demand data" message="No availability or demand observations match the current filters." />
              )}
              <div className="mt-2 flex flex-wrap gap-2 text-[11px] text-slate-500">
                <span className="chip">{availability.data?.measurement_note}</span>
                <span className="chip">{demand.data?.measurement_note}</span>
              </div>
            </Section>

            <Section
              title="Market-gap signals"
              description="Potential supply-demand gaps indicated by available data. Not a profitability or trade assessment."
              actions={<Badge tone="amber">Evidence-linked</Badge>}
            >
              {opportunities.loading ? <Loading /> : null}
              {opportunities.data ? (
                opportunities.data.signals?.length ? (
                  <div className="space-y-2">
                    {opportunities.data.signals.map((signal: any) => (
                      <div key={signal.geography_id} className="rounded-lg border border-slate-200 px-3 py-2">
                        <div className="flex items-center justify-between gap-2">
                          <p className="text-xs font-semibold text-slate-700">{signal.geography_name}</p>
                          <StatusBadge status={signal.status} />
                        </div>
                        {signal.status !== "insufficient_data" ? (
                          <>
                            <p className="mt-1 text-xs text-slate-600">
                              Gap: <span className="font-semibold">{formatSigned(signal.gap_tonnes, 0)} t</span>{" "}
                              ({formatPct(signal.gap_pct_of_demand)} of demand)
                            </p>
                            <JsonBlock data={signal.inputs} label="Signal inputs" />
                          </>
                        ) : (
                          <p className="mt-1 text-xs text-slate-500">Missing: {signal.missing_inputs?.join(", ")}</p>
                        )}
                      </div>
                    ))}
                  </div>
                ) : (
                  <EmptyState title="No market-gap signals" message="No supply/demand gaps are supportable with current inputs." />
                )
              ) : null}
            </Section>
          </div>

          <Section title="Price forecast reference" description="Latest versioned price forecast from the shared Forecasting Engine.">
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
              <EmptyState title="No forecast available" message="Run a price forecast from the Forecasts page." />
            )}
          </Section>

          <Section title="Freshness and caveats" description="MarketPulse is not guaranteed to be real-time.">
            <CaveatList
              caveats={[
                "Each price preserves commodity, market, date, unit and currency, or an explicit quality issue.",
                "Comparisons require matching units and currencies; no unstated exchange rate is applied.",
                "Availability and demand are labelled as measured or estimated and must not be treated as a national stock figure.",
                "A market gap is not a profitability assessment; logistics, costs and transaction data are not modelled.",
                "Freshness reflects source cadence, not real-time latency.",
              ]}
            />
            <SourceLine
              source={prices.data.meta?.sources?.join(", ")}
              period={prices.data.meta?.latest_observation_period}
              staleness={prices.data.meta?.staleness_days}
              quality={`${prices.data.meta?.observation_count} observations`}
            />
          </Section>
        </div>
      ) : null}
    </div>
  );
}
