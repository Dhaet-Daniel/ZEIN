import { useMemo, useState } from "react";
import {
  Badge,
  CaveatList,
  EmptyState,
  ErrorBox,
  JsonBlock,
  Loading,
  PageHeader,
  Section,
} from "../components/ui";
import { formatNumber, titleCase } from "../lib/format";
import { useApi } from "../lib/useApi";

const NODE_LABELS: Record<string, string> = {
  RAINFALL_MM: "Rainfall",
  PRODUCTION_TONNES: "Crop production",
  AVAILABILITY_TONNES: "Market availability",
  MARKET_PRICE: "Market price",
  FOOD_SECURITY_RISK: "Food-security risk",
};

export function RelationshipsPage() {
  const relationships = useApi<any>("/ere/relationships");
  const impacts = useApi<any>("/ere/impacts?commodity_id=MAIZE");
  const [selectedLink, setSelectedLink] = useState("REL-FC-01");

  const relationshipByCode = useMemo(() => {
    const map = new Map<string, any>();
    for (const relationship of relationships.data?.relationships || []) {
      map.set(relationship.code, relationship);
    }
    return map;
  }, [relationships.data]);

  const links = impacts.data?.links || [];
  const selected = links.find((link: any) => link.code === selectedLink) || links[0];
  const selectedDefinition = selected ? relationshipByCode.get(selected.code) : null;

  return (
    <div>
      <PageHeader
        title="Economic Relationship Engine"
        description="Explicit, versioned relationships between economic variables. Statistical association supports expert-defined hypotheses; it is never presented as proof of causation."
        actions={<Badge tone="amber">Association ≠ causation</Badge>}
      />

      <div className="mb-5 rounded-xl border border-amber-200 bg-amber-50 px-5 py-4">
        <p className="text-sm font-semibold text-amber-900">Scientific integrity statement</p>
        <p className="mt-1 text-sm leading-relaxed text-amber-800">
          The values below are lag-aligned Pearson correlations on synthetic demonstration data.
          They describe co-movement, not causal effects. Confounders such as inflation, irrigation,
          trade, fuel prices and policy are not controlled. Any causal claim would require an
          appropriate causal method and domain review.
        </p>
      </div>

      {relationships.loading || impacts.loading ? <Loading label="Evaluating relationship chains…" /> : null}
      {relationships.error ? <ErrorBox message={relationships.error} onRetry={relationships.reload} /> : null}
      {impacts.error ? <ErrorBox message={impacts.error} onRetry={impacts.reload} /> : null}

      {impacts.data ? (
        <div className="space-y-6">
          <Section
            title="Impact chain"
            description={impacts.data.narrative}
            actions={
              <Badge tone="blue">
                chain index {impacts.data.summary?.chain_strength_index}
              </Badge>
            }
          >
            <div className="flex flex-col gap-3 lg:flex-row lg:items-stretch">
              {["RAINFALL_MM", "PRODUCTION_TONNES", "AVAILABILITY_TONNES", "MARKET_PRICE"].map((node, index) => {
                const link = links[index];
                return (
                  <div key={node} className="flex flex-1 flex-col gap-3 lg:flex-row lg:items-center">
                    <div className="flex-1 rounded-xl border border-slate-200 bg-slate-50 px-4 py-4">
                      <p className="text-[10px] font-semibold uppercase tracking-wide text-slate-400">
                        {node === "RAINFALL_MM" ? "Driver" : node === "MARKET_PRICE" ? "Outcome" : "Intermediate"}
                      </p>
                      <p className="mt-1 text-sm font-semibold text-slate-800">{NODE_LABELS[node]}</p>
                      <p className="mt-1 text-[11px] text-slate-500">{titleCase(node)}</p>
                    </div>
                    {index < 3 && link ? (
                      <div className="flex flex-col items-center justify-center rounded-lg border border-dashed border-brand-300 bg-brand-50 px-3 py-2 text-center lg:min-w-[128px]">
                        <span className="text-lg text-brand-700" aria-hidden>
                          →
                        </span>
                        <span className="text-[11px] font-semibold text-brand-800">
                          {link.evaluation_status === "evaluated"
                            ? `r ${link.summary.weighted_correlation > 0 ? "+" : ""}${link.summary.weighted_correlation.toFixed(2)}`
                            : "not evaluated"}
                        </span>
                        <span className="text-[10px] text-brand-700">lag {link.lag_months}m</span>
                      </div>
                    ) : null}
                  </div>
                );
              })}
            </div>
            <p className="mt-4 rounded-lg bg-slate-50 px-3 py-2 text-xs text-slate-500">
              Chain strength index = product of absolute link correlations. A descriptive
              association index, not a probability or a causal multiplier. All observed directions
              consistent with hypotheses:{" "}
              <span className="font-semibold">
                {impacts.data.summary?.all_directions_consistent_with_hypothesis ? "yes" : "no"}
              </span>
              .
            </p>
          </Section>

          <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
            <Section
              className="xl:col-span-2"
              title="Evaluated links"
              description="Each link carries a claimed direction, observed association, sample size and consistency check."
            >
              <div className="space-y-3">
                {links.map((link: any) => (
                  <button
                    key={link.code}
                    type="button"
                    onClick={() => setSelectedLink(link.code)}
                    className={`w-full rounded-xl border px-4 py-3 text-left transition ${
                      selectedLink === link.code
                        ? "border-brand-400 bg-brand-50/60 ring-1 ring-brand-200"
                        : "border-slate-200 hover:border-slate-300"
                    }`}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <p className="text-sm font-semibold text-slate-800">{link.name}</p>
                      <div className="flex items-center gap-2">
                        <Badge tone="slate">{titleCase(link.relationship_type)}</Badge>
                        {link.evaluation_status === "evaluated" ? (
                          <Badge tone={link.summary.direction_consistent_with_hypothesis ? "green" : "amber"}>
                            {link.summary.strength}
                          </Badge>
                        ) : (
                          <Badge tone="slate">not evaluated</Badge>
                        )}
                      </div>
                    </div>
                    {link.evaluation_status === "evaluated" ? (
                      <p className="mt-1 text-xs text-slate-500">
                        Claimed {link.claimed_direction} · observed {link.summary.direction_observed} · r =
                        {" "}
                        {link.summary.weighted_correlation > 0 ? "+" : ""}
                        {link.summary.weighted_correlation.toFixed(3)} · pooled r ={" "}
                        {link.summary.pooled_correlation?.toFixed(3)} · n = {formatNumber(link.summary.n_pairs, 0)} pairs
                        across {link.summary.n_geographies} districts · lag {link.lag_months}m
                      </p>
                    ) : (
                      <p className="mt-1 text-xs text-slate-500">{link.reason}</p>
                    )}
                  </button>
                ))}
              </div>
              <div className="mt-4 rounded-lg bg-slate-50 px-3 py-2 text-xs text-slate-500">
                Content is evaluated by the ERE service and returned as evidence-linked output. The
                dashboard does not compute relationships.
              </div>
            </Section>

            <Section title="Evidence and limitations" description="Selected link definition from the versioned catalogue.">
              {selectedDefinition ? (
                <div className="space-y-3 text-sm">
                  <div className="flex flex-wrap gap-2">
                    <Badge tone="blue">v{selectedDefinition.version}</Badge>
                    <Badge tone={selectedDefinition.validation_state === "provisional" ? "amber" : "slate"}>
                      {titleCase(selectedDefinition.validation_state)}
                    </Badge>
                    <Badge tone="slate">{selectedDefinition.reviewer}</Badge>
                  </div>
                  <div>
                    <p className="label">Confounders</p>
                    <div className="mt-1 flex flex-wrap gap-1.5">
                      {selectedDefinition.confounders?.map((item: string) => (
                        <span key={item} className="chip">{item}</span>
                      ))}
                    </div>
                  </div>
                  <div>
                    <p className="label">Limitations</p>
                    <p className="mt-1 text-xs leading-relaxed text-slate-600">{selectedDefinition.limitations}</p>
                  </div>
                  <div>
                    <p className="label">Evidence</p>
                    {selectedDefinition.evidence?.length ? (
                      selectedDefinition.evidence.map((item: any) => (
                        <div key={item.id} className="mt-1 rounded-lg border border-slate-200 px-3 py-2">
                          <p className="text-xs font-semibold text-slate-700">{item.title}</p>
                          <p className="text-[11px] text-slate-500">{item.reference}</p>
                          <p className="mt-1 text-[11px] text-slate-400">
                            {item.method} · {item.validation_state}
                          </p>
                        </div>
                      ))
                    ) : (
                      <p className="mt-1 text-xs text-slate-500">No evidence records attached.</p>
                    )}
                  </div>
                  <JsonBlock data={selectedDefinition} label="Definition payload" />
                </div>
              ) : (
                <EmptyState title="No definition" message="Select an evaluated link." />
              )}
            </Section>
          </div>

          <Section
            title="District associations"
            description="Per-district correlation for the selected link. Small samples and local confounders limit interpretation."
          >
            {selected?.evaluation_status === "evaluated" ? (
              <div className="overflow-x-auto">
                <table className="w-full min-w-[640px]">
                  <thead>
                    <tr className="border-b border-slate-200">
                      <th scope="col" className="th">District</th>
                      <th scope="col" className="th">n</th>
                      <th scope="col" className="th">Correlation</th>
                      <th scope="col" className="th">Strength</th>
                      <th scope="col" className="th">Direction</th>
                      <th scope="col" className="th">Sample period</th>
                    </tr>
                  </thead>
                  <tbody>
                    {selected.groups.map((group: any) => (
                      <tr key={group.geography_id} className="border-b border-slate-100 last:border-0">
                        <td className="td font-medium text-slate-800">{group.geography_name}</td>
                        <td className="td">{group.n}</td>
                        <td className="td font-semibold">
                          {group.correlation > 0 ? "+" : ""}
                          {group.correlation.toFixed(3)}
                        </td>
                        <td className="td">{titleCase(group.strength)}</td>
                        <td className="td">{titleCase(group.direction_observed)}</td>
                        <td className="td text-slate-500">{group.sample_periods?.join(" to ")}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <EmptyState title="Not evaluated" message={selected?.reason || "This link remains a hypothesis."} />
            )}
            <div className="mt-3">
              <CaveatList caveats={impacts.data.caveats} />
            </div>
            <p className="mt-3 text-xs text-slate-500">{impacts.data.method}</p>
          </Section>

          <Section
            title="Relationship catalogue"
            description="Versioned definitions with validation state. Hypotheses are clearly distinguished from evaluated links."
          >
            <div className="overflow-x-auto">
              <table className="w-full min-w-[860px]">
                <thead>
                  <tr className="border-b border-slate-200">
                    <th scope="col" className="th">Code</th>
                    <th scope="col" className="th">Relationship</th>
                    <th scope="col" className="th">Type</th>
                    <th scope="col" className="th">Direction</th>
                    <th scope="col" className="th">Lag</th>
                    <th scope="col" className="th">Validation</th>
                    <th scope="col" className="th">Version</th>
                    <th scope="col" className="th">Evidence</th>
                  </tr>
                </thead>
                <tbody>
                  {(relationships.data?.relationships || []).map((relationship: any) => (
                    <tr key={relationship.id} className="border-b border-slate-100 last:border-0">
                      <td className="td font-mono text-xs text-slate-500">{relationship.code}</td>
                      <td className="td">
                        <p className="font-medium text-slate-800">{relationship.name}</p>
                        <p className="text-[11px] text-slate-400">
                          {NODE_LABELS[relationship.source_indicator_code] || relationship.source_indicator_code} →{" "}
                          {NODE_LABELS[relationship.target_indicator_code] || relationship.target_indicator_code}
                        </p>
                      </td>
                      <td className="td">{titleCase(relationship.relationship_type)}</td>
                      <td className="td">{titleCase(relationship.direction)}</td>
                      <td className="td">{relationship.lag_months}m</td>
                      <td className="td">
                        <Badge tone={relationship.validation_state === "hypothesis" ? "amber" : "blue"}>
                          {titleCase(relationship.validation_state)}
                        </Badge>
                      </td>
                      <td className="td">v{relationship.version}</td>
                      <td className="td">{relationship.evidence?.length || 0}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Section>
        </div>
      ) : null}
    </div>
  );
}
