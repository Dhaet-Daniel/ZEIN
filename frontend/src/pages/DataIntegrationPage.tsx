import { useState, type FormEvent } from "react";
import { api } from "../lib/api";
import { useAuth } from "../context/AuthContext";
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
  SeverityBadge,
  StatCard,
  StatusBadge,
} from "../components/ui";
import { formatDateTime, formatNumber, titleCase } from "../lib/format";
import { useApi } from "../lib/useApi";

const WORKFLOW = [
  "Register source",
  "Upload batch",
  "Validate & quarantine",
  "Standardise",
  "Curated observations",
  "Lineage & audit",
];

export function DataIntegrationPage() {
  const { token, can } = useAuth();
  const schemas = useApi<any>("/schemas");
  const datasets = useApi<any>("/datasets");
  const sources = useApi<any>("/data-sources");
  const jobs = useApi<any>("/ingestion-jobs");
  const freshness = useApi<any>("/freshness");
  const refs = useApi<any>("/reference/catalogue");

  const [severityFilter, setSeverityFilter] = useState("");
  const issues = useApi<any>(`/quality-issues${severityFilter ? `?severity=${severityFilter}` : ""}`);

  const [selectedJobId, setSelectedJobId] = useState<string | null>(null);
  const jobDetail = useApi<any>(selectedJobId ? `/ingestion-jobs/${selectedJobId}` : null);
  const [lineageDataset, setLineageDataset] = useState<string | null>(null);
  const lineage = useApi<any>(lineageDataset ? `/lineage?dataset_id=${lineageDataset}` : null);

  const [uploadDataset, setUploadDataset] = useState("DSET-RAINFALL");
  const [file, setFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [uploadResult, setUploadResult] = useState<any>(null);

  const [demoLoading, setDemoLoading] = useState(false);
  const [demoResetting, setDemoResetting] = useState(false);
  const [demoResult, setDemoResult] = useState<any>(null);

  const [showSourceForm, setShowSourceForm] = useState(false);
  const [sourceForm, setSourceForm] = useState({ name: "", provider: "", organization_code: "ORG-MOA", contact: "" });
  const [sourceError, setSourceError] = useState<string | null>(null);

  const [showDatasetForm, setShowDatasetForm] = useState(false);
  const [datasetForm, setDatasetForm] = useState({
    name: "",
    description: "",
    source_id: "SRC-MOA",
    domain: "farmchain",
    schema_type: "rainfall",
    indicator_codes: "RAINFALL_MM",
    classification: "internal",
  });
  const [datasetError, setDatasetError] = useState<string | null>(null);

  const canSubmit = can("admin", "steward", "contributor");
  const canManage = can("admin", "steward");
  const isAdmin = can("admin");

  function reloadAll() {
    datasets.reload();
    sources.reload();
    jobs.reload();
    issues.reload();
    freshness.reload();
  }

  async function handleUpload(event: FormEvent) {
    event.preventDefault();
    if (!token || !file) return;
    setUploading(true);
    setUploadError(null);
    setUploadResult(null);
    try {
      const form = new FormData();
      form.append("dataset_id", uploadDataset);
      form.append("file", file);
      const result = await api<any>("/ingestion-jobs", { method: "POST", token, form });
      setUploadResult(result);
      setSelectedJobId(result.id);
      reloadAll();
    } catch (err: any) {
      setUploadError(err?.message || "Upload failed");
    } finally {
      setUploading(false);
    }
  }

  async function loadDemo() {
    if (!token) return;
    setDemoLoading(true);
    setDemoResult(null);
    try {
      const result = await api<any>("/demo/load?force=true", { method: "POST", token });
      setDemoResult(result);
      reloadAll();
    } catch (err: any) {
      setDemoResult({ ok: false, error: err?.message || "Demo load failed" });
    } finally {
      setDemoLoading(false);
    }
  }


  async function resetDemo() {
    if (!token) return;
    const confirmed = window.confirm(
      "Reset ONLY the synthetic demo data? Institutional datasets, users and audit history will not be touched."
    );
    if (!confirmed) return;
    setDemoResetting(true);
    setDemoResult(null);
    try {
      const result = await api<any>("/demo/reset", { method: "POST", token });
      setDemoResult(result);
      reloadAll();
    } catch (err: any) {
      setDemoResult({ ok: false, error: err?.message || "Demo reset failed" });
    } finally {
      setDemoResetting(false);
    }
  }

  async function submitSource(event: FormEvent) {
    event.preventDefault();
    if (!token) return;
    setSourceError(null);
    try {
      await api("/data-sources", {
        method: "POST",
        token,
        body: { ...sourceForm, provider: sourceForm.provider || sourceForm.name },
      });
      setShowSourceForm(false);
      setSourceForm({ name: "", provider: "", organization_code: "ORG-MOA", contact: "" });
      sources.reload();
    } catch (err: any) {
      setSourceError(err?.message || "Registration failed");
    }
  }

  async function submitDataset(event: FormEvent) {
    event.preventDefault();
    if (!token) return;
    setDatasetError(null);
    try {
      await api("/datasets", {
        method: "POST",
        token,
        body: {
          ...datasetForm,
          indicator_codes: datasetForm.indicator_codes
            .split(",")
            .map((item) => item.trim())
            .filter(Boolean),
        },
      });
      setShowDatasetForm(false);
      setDatasetForm({
        name: "",
        description: "",
        source_id: "SRC-MOA",
        domain: "farmchain",
        schema_type: "rainfall",
        indicator_codes: "RAINFALL_MM",
        classification: "internal",
      });
      datasets.reload();
    } catch (err: any) {
      setDatasetError(err?.message || "Registration failed");
    }
  }

  return (
    <div>
      <PageHeader
        title="Data Integration & Governance"
        description="Phase 1 foundation: register sources, ingest batches, validate, quarantine, standardise, and preserve provenance before any intelligence is produced."
        actions={
          isAdmin ? (
            <div className="no-print flex flex-wrap gap-2">
              <button
                type="button"
                className="btn-ghost"
                onClick={() => void resetDemo()}
                disabled={demoResetting || demoLoading}
                title="Clear and rebuild only the synthetic demo data (isolated from institutional data)"
              >
                {demoResetting ? "Resetting demo..." : "Reset demo data"}
              </button>
              <button
                type="button"
                className="btn-primary"
                onClick={() => void loadDemo()}
                disabled={demoLoading || demoResetting}
              >
                {demoLoading ? "Loading demo..." : "Load demo datasets"}
              </button>
            </div>
          ) : (
            <Badge tone="slate">Admin required to reload demo</Badge>
          )
        }
      />

      <div className="mb-5 flex flex-wrap items-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-3 shadow-card">
        {WORKFLOW.map((step, index) => (
          <div key={step} className="flex items-center gap-2">
            <span className="flex h-6 w-6 items-center justify-center rounded-full bg-ink-900 text-[11px] font-bold text-white">
              {index + 1}
            </span>
            <span className="text-xs font-medium text-slate-700">{step}</span>
            {index < WORKFLOW.length - 1 ? <span className="mx-1 text-slate-300">→</span> : null}
          </div>
        ))}
      </div>

      {demoResult ? (
        <div className="mb-5 rounded-xl border border-brand-200 bg-brand-50 px-4 py-3 text-sm">
          <p className="font-semibold text-brand-800">
            {demoResult.ok === false
              ? "Demo operation failed"
              : demoResult.demo_dataset_ids
              ? "Demo environment reset to the approved baseline"
              : "Demo datasets processed through the ingestion pipeline"}
          </p>
          {demoResult.ok === false ? (
            <p className="text-brand-700">{demoResult.error}</p>
          ) : (
            <>
              <p className="mt-1 text-xs text-brand-700">
                {(demoResult.reloaded ?? demoResult.totals)?.observations} curated observations ·{" "}
                {(demoResult.reloaded ?? demoResult.totals)?.ingestion_jobs} ingestion jobs ·{" "}
                {(demoResult.reloaded ?? demoResult.totals)?.forecast_runs} forecast runs.
                {demoResult.demo_dataset_ids
                  ? ` Reset cleared ${demoResult.cleared?.observations ?? 0} demo rows and rebuilt isolated demo data only.`
                  : " Re-ingesting is safe: duplicate detection prevents duplicate observations."}
              </p>
              <JsonBlock data={demoResult} label="Demo load result" />
            </>
          )}
        </div>
      ) : null}

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
        <Section
          className="xl:col-span-2"
          title="Submit a dataset"
          description="Controlled CSV upload. The raw batch is preserved, validated, standardised and linked to every accepted observation."
        >
          {canSubmit ? (
            <form onSubmit={handleUpload} className="space-y-3">
              <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                <Field label="Target dataset">
                  <select className="input" value={uploadDataset} onChange={(event) => setUploadDataset(event.target.value)}>
                    {(datasets.data?.datasets || []).map((dataset: any) => (
                      <option key={dataset.id} value={dataset.id}>
                        {dataset.name} ({dataset.schema_type})
                      </option>
                    ))}
                  </select>
                </Field>
                <Field label="CSV file">
                  <input
                    className="input file:mr-3 file:rounded-md file:border-0 file:bg-ink-900 file:px-3 file:py-1 file:text-xs file:font-semibold file:text-white"
                    type="file"
                    accept=".csv,text/csv"
                    onChange={(event) => setFile(event.target.files?.[0] || null)}
                  />
                </Field>
              </div>
              {uploadError ? <p className="rounded-lg bg-rose-50 px-3 py-2 text-xs text-rose-700 ring-1 ring-rose-200">{uploadError}</p> : null}
              <div className="flex items-center gap-2">
                <button type="submit" className="btn-dark" disabled={uploading || !file}>
                  {uploading ? "Ingesting…" : "Upload & validate"}
                </button>
                <span className="text-xs text-slate-500">CSV only · 10 MB limit</span>
              </div>
            </form>
          ) : (
            <EmptyState
              title="Upload permission required"
              message="Data contributors, stewards and administrators can submit data. Your role can review permitted metadata."
            />
          )}

          {uploadResult ? (
            <div className="mt-4 rounded-xl border border-slate-200 bg-slate-50 p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="text-sm font-semibold text-slate-800">Validation result · {uploadResult.dataset_name}</p>
                <StatusBadge status={uploadResult.status} />
              </div>
              <div className="mt-3 grid grid-cols-2 gap-2 text-xs sm:grid-cols-3 lg:grid-cols-5">
                <div className="rounded-lg bg-white px-2.5 py-2"><p className="text-slate-400">Received</p><p className="font-bold">{uploadResult.rows_received}</p></div>
                <div className="rounded-lg bg-white px-2.5 py-2"><p className="text-slate-400">Accepted</p><p className="font-bold text-brand-700">{uploadResult.rows_accepted}</p></div>
                <div className="rounded-lg bg-white px-2.5 py-2"><p className="text-slate-400">Rejected</p><p className="font-bold text-rose-600">{uploadResult.rows_rejected}</p></div>
                <div className="rounded-lg bg-white px-2.5 py-2"><p className="text-slate-400">Duplicates</p><p className="font-bold text-amber-600">{uploadResult.rows_duplicate}</p></div>
                <div className="rounded-lg bg-white px-2.5 py-2"><p className="text-slate-400">Observations</p><p className="font-bold">{uploadResult.observations_accepted}</p></div>
              </div>
              <p className="mt-2 text-[11px] text-slate-500">
                Batch hash {uploadResult.content_hash?.slice(0, 18)}… · raw file preserved at {uploadResult.raw_file_path}
              </p>
            </div>
          ) : null}
        </Section>

        <Section title="Governance guarantees" description="What the pipeline enforces before intelligence is possible.">
          <CaveatList
            tone="green"
            caveats={[
              "Original batch preserved; corrections create a new version, never overwrite history.",
              "Invalid rows quarantined with reason codes; valid rows are not blocked.",
              "Natural-key duplicate detection prevents duplicate accepted observations.",
              "Every curated observation records source, dataset, version, job, raw row and transformations.",
              "Freshness and missing-data states propagate to analytics and the dashboard.",
            ]}
          />
        </Section>
      </div>

      <div className="mt-6 space-y-6">
        <Section
          title="Dataset registry"
          description="Registered datasets with source ownership, schema contract, classification and last ingestion."
          actions={
            canManage ? (
              <button type="button" className="btn-ghost text-xs" onClick={() => setShowDatasetForm((value) => !value)}>
                {showDatasetForm ? "Close" : "Register dataset"}
              </button>
            ) : null
          }
        >
          {showDatasetForm ? (
            <form onSubmit={submitDataset} className="mb-4 grid grid-cols-1 gap-3 rounded-xl border border-slate-200 bg-slate-50 p-4 md:grid-cols-3">
              <Field label="Name">
                <input className="input" value={datasetForm.name} onChange={(event) => setDatasetForm({ ...datasetForm, name: event.target.value })} required />
              </Field>
              <Field label="Source">
                <select className="input" value={datasetForm.source_id} onChange={(event) => setDatasetForm({ ...datasetForm, source_id: event.target.value })}>
                  {(sources.data?.sources || []).map((source: any) => (
                    <option key={source.id} value={source.id}>{source.name}</option>
                  ))}
                </select>
              </Field>
              <Field label="Schema type">
                <select className="input" value={datasetForm.schema_type} onChange={(event) => setDatasetForm({ ...datasetForm, schema_type: event.target.value })}>
                  {Object.entries(schemas.data?.schemas || {}).map(([key, value]: any) => (
                    <option key={key} value={key}>{value.label}</option>
                  ))}
                </select>
              </Field>
              <Field label="Domain">
                <select className="input" value={datasetForm.domain} onChange={(event) => setDatasetForm({ ...datasetForm, domain: event.target.value })}>
                  <option value="farmchain">FarmChain</option>
                  <option value="marketpulse">MarketPulse</option>
                </select>
              </Field>
              <Field label="Indicator codes (comma separated)">
                <input className="input" value={datasetForm.indicator_codes} onChange={(event) => setDatasetForm({ ...datasetForm, indicator_codes: event.target.value })} />
              </Field>
              <Field label="Description">
                <input className="input" value={datasetForm.description} onChange={(event) => setDatasetForm({ ...datasetForm, description: event.target.value })} />
              </Field>
              {datasetError ? <p className="md:col-span-3 text-xs text-rose-600">{datasetError}</p> : null}
              <div className="md:col-span-3">
                <button type="submit" className="btn-primary text-xs">Register dataset</button>
              </div>
            </form>
          ) : null}

          {datasets.loading ? <Loading /> : null}
          {datasets.data ? (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[980px]">
                <thead>
                  <tr className="border-b border-slate-200">
                    <th scope="col" className="th">Dataset</th>
                    <th scope="col" className="th">Source</th>
                    <th scope="col" className="th">Domain</th>
                    <th scope="col" className="th">Schema</th>
                    <th scope="col" className="th">Status</th>
                    <th scope="col" className="th">Observations</th>
                    <th scope="col" className="th">Last ingested</th>
                    <th scope="col" className="th">Provenance</th>
                  </tr>
                </thead>
                <tbody>
                  {datasets.data.datasets.map((dataset: any) => (
                    <tr key={dataset.id} className="border-b border-slate-100 last:border-0">
                      <td className="td">
                        <p className="font-medium text-slate-800">{dataset.name}</p>
                        <p className="text-[11px] text-slate-400">{dataset.id}</p>
                      </td>
                      <td className="td">{dataset.source_id}</td>
                      <td className="td">{titleCase(dataset.domain)}</td>
                      <td className="td">{titleCase(dataset.schema_type)}</td>
                      <td className="td"><Badge tone="green">{titleCase(dataset.status)}</Badge></td>
                      <td className="td font-semibold">{formatNumber(dataset.observation_count, 0)}</td>
                      <td className="td text-slate-500">{formatDateTime(dataset.last_ingested_at)}</td>
                      <td className="td">
                        <button type="button" className="link text-xs" onClick={() => setLineageDataset(dataset.id)}>
                          View lineage
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : null}
        </Section>

        <Section
          title="Source registry"
          description="Institutional sources, ownership and classification. Synthetic demo sources are explicitly marked."
          actions={
            canManage ? (
              <button type="button" className="btn-ghost text-xs" onClick={() => setShowSourceForm((value) => !value)}>
                {showSourceForm ? "Close" : "Register source"}
              </button>
            ) : null
          }
        >
          {showSourceForm ? (
            <form onSubmit={submitSource} className="mb-4 grid grid-cols-1 gap-3 rounded-xl border border-slate-200 bg-slate-50 p-4 md:grid-cols-4">
              <Field label="Name">
                <input className="input" value={sourceForm.name} onChange={(event) => setSourceForm({ ...sourceForm, name: event.target.value })} required />
              </Field>
              <Field label="Provider">
                <input className="input" value={sourceForm.provider} onChange={(event) => setSourceForm({ ...sourceForm, provider: event.target.value })} />
              </Field>
              <Field label="Owner organisation">
                <select className="input" value={sourceForm.organization_code} onChange={(event) => setSourceForm({ ...sourceForm, organization_code: event.target.value })}>
                  {(refs.data?.organizations || []).map((org: any) => (
                    <option key={org.code} value={org.code}>{org.name}</option>
                  ))}
                </select>
              </Field>
              <Field label="Contact">
                <input className="input" value={sourceForm.contact} onChange={(event) => setSourceForm({ ...sourceForm, contact: event.target.value })} />
              </Field>
              {sourceError ? <p className="md:col-span-4 text-xs text-rose-600">{sourceError}</p> : null}
              <div className="md:col-span-4">
                <button type="submit" className="btn-primary text-xs">Register source</button>
              </div>
            </form>
          ) : null}

          {sources.data ? (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[820px]">
                <thead>
                  <tr className="border-b border-slate-200">
                    <th scope="col" className="th">Source</th>
                    <th scope="col" className="th">Provider</th>
                    <th scope="col" className="th">Owner</th>
                    <th scope="col" className="th">Type</th>
                    <th scope="col" className="th">Classification</th>
                    <th scope="col" className="th">Synthetic</th>
                  </tr>
                </thead>
                <tbody>
                  {sources.data.sources.map((source: any) => (
                    <tr key={source.id} className="border-b border-slate-100 last:border-0">
                      <td className="td">
                        <p className="font-medium text-slate-800">{source.name}</p>
                        <p className="text-[11px] text-slate-400">{source.id}</p>
                      </td>
                      <td className="td text-slate-600">{source.provider}</td>
                      <td className="td">{source.organization_code || "—"}</td>
                      <td className="td">{titleCase(source.source_type)}</td>
                      <td className="td">{titleCase(source.classification)}</td>
                      <td className="td"><Badge tone={source.is_synthetic ? "amber" : "green"}>{source.is_synthetic ? "Yes" : "No"}</Badge></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : null}
        </Section>

        <Section title="Ingestion jobs" description="Every batch is traceable: who submitted it, when, what happened and how many records were quarantined.">
          {jobs.data ? (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[960px]">
                <thead>
                  <tr className="border-b border-slate-200">
                    <th scope="col" className="th">Job</th>
                    <th scope="col" className="th">Dataset</th>
                    <th scope="col" className="th">Status</th>
                    <th scope="col" className="th">Received</th>
                    <th scope="col" className="th">Accepted</th>
                    <th scope="col" className="th">Rejected</th>
                    <th scope="col" className="th">Duplicates</th>
                    <th scope="col" className="th">Observations</th>
                    <th scope="col" className="th">Started</th>
                  </tr>
                </thead>
                <tbody>
                  {jobs.data.jobs.slice(0, 12).map((job: any) => (
                    <tr
                      key={job.id}
                      className="cursor-pointer border-b border-slate-100 last:border-0 hover:bg-slate-50"
                      onClick={() => setSelectedJobId(job.id)}
                    >
                      <td className="td font-mono text-[11px] text-slate-500">{job.id}</td>
                      <td className="td">{job.dataset_name}</td>
                      <td className="td"><StatusBadge status={job.status} /></td>
                      <td className="td">{job.rows_received}</td>
                      <td className="td font-semibold text-brand-700">{job.rows_accepted}</td>
                      <td className="td font-semibold text-rose-600">{job.rows_rejected}</td>
                      <td className="td text-amber-600">{job.rows_duplicate}</td>
                      <td className="td">{job.observations_accepted}</td>
                      <td className="td text-slate-500">{formatDateTime(job.started_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <Loading />
          )}

          {jobDetail.data ? (
            <div className="mt-4 rounded-xl border border-slate-200 bg-slate-50 p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="text-sm font-semibold text-slate-800">Job detail · {jobDetail.data.id}</p>
                <StatusBadge status={jobDetail.data.status} />
              </div>
              <div className="mt-3 grid grid-cols-1 gap-3 md:grid-cols-2">
                <div className="rounded-lg bg-white p-3 text-xs">
                  <p className="label">Batch</p>
                  <p className="mt-1">File: {jobDetail.data.original_filename}</p>
                  <p>Hash: {jobDetail.data.content_hash}</p>
                  <p>Raw path: {jobDetail.data.raw_file_path}</p>
                  <p>Dataset version: {jobDetail.data.dataset_version?.version} ({jobDetail.data.dataset_version?.id})</p>
                  <p>Submitted by: {jobDetail.data.created_by}</p>
                </div>
                <div className="rounded-lg bg-white p-3 text-xs">
                  <p className="label">Outcome</p>
                  <p className="mt-1">Received {jobDetail.data.rows_received} · accepted {jobDetail.data.rows_accepted} · rejected {jobDetail.data.rows_rejected} · duplicates {jobDetail.data.rows_duplicate}</p>
                  <p>Observations accepted: {jobDetail.data.observations_accepted}</p>
                  <p>Warnings: {jobDetail.data.warnings} · errors: {jobDetail.data.errors}</p>
                  <p>Error summary: {jobDetail.data.error_summary || "—"}</p>
                </div>
              </div>
              <p className="mt-3 text-xs font-semibold text-slate-700">Quality issues for this batch</p>
              {jobDetail.data.quality_issues?.length ? (
                <div className="mt-2 space-y-1.5">
                  {jobDetail.data.quality_issues.map((issue: any) => (
                    <div key={issue.id} className="rounded-lg bg-white px-3 py-2 text-xs">
                      <div className="flex items-center gap-2">
                        <SeverityBadge severity={issue.severity} />
                        <span className="font-mono text-[11px] text-slate-500">{issue.code}</span>
                        <span className="text-slate-400">row {issue.row_number}</span>
                      </div>
                      <p className="mt-1 text-slate-600">{issue.message}</p>
                      <JsonBlock data={issue.raw_row} label="Quarantined raw row" />
                    </div>
                  ))}
                </div>
              ) : (
                <p className="mt-2 text-xs text-slate-500">No quality issues recorded for this batch.</p>
              )}
            </div>
          ) : null}
        </Section>

        <Section
          title="Quality issues"
          description="Row-level validation warnings and errors. Invalid records are quarantined, not silently coerced."
          actions={
            <select className="input w-40 text-xs" value={severityFilter} onChange={(event) => setSeverityFilter(event.target.value)}>
              <option value="">All severities</option>
              <option value="error">Errors</option>
              <option value="warning">Warnings</option>
            </select>
          }
        >
          {issues.data ? (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[820px]">
                <thead>
                  <tr className="border-b border-slate-200">
                    <th scope="col" className="th">Severity</th>
                    <th scope="col" className="th">Code</th>
                    <th scope="col" className="th">Dataset</th>
                    <th scope="col" className="th">Row</th>
                    <th scope="col" className="th">Message</th>
                    <th scope="col" className="th">Status</th>
                  </tr>
                </thead>
                <tbody>
                  {issues.data.issues.slice(0, 40).map((issue: any) => (
                    <tr key={issue.id} className="border-b border-slate-100 last:border-0">
                      <td className="td"><SeverityBadge severity={issue.severity} /></td>
                      <td className="td font-mono text-xs">{issue.code}</td>
                      <td className="td">{issue.dataset_id}</td>
                      <td className="td">{issue.row_number}</td>
                      <td className="td text-slate-600">{issue.message}</td>
                      <td className="td">{titleCase(issue.status)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <p className="mt-2 text-xs text-slate-500">
                {issues.data.counts_by_severity?.error || 0} errors · {issues.data.counts_by_severity?.warning || 0} warnings
              </p>
            </div>
          ) : (
            <Loading />
          )}
        </Section>

        <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
          <Section title="Freshness" description="Elapsed time since the latest accepted observation by dataset.">
            {freshness.data ? (
              <div className="overflow-x-auto">
                <table className="w-full min-w-[560px]">
                  <thead>
                    <tr className="border-b border-slate-200">
                      <th scope="col" className="th">Dataset</th>
                      <th scope="col" className="th">Status</th>
                      <th scope="col" className="th">Latest period</th>
                      <th scope="col" className="th">Staleness</th>
                      <th scope="col" className="th">Cadence</th>
                    </tr>
                  </thead>
                  <tbody>
                    {freshness.data.datasets.map((dataset: any) => (
                      <tr key={dataset.dataset_id} className="border-b border-slate-100 last:border-0">
                        <td className="td font-medium text-slate-800">{dataset.dataset_name}</td>
                        <td className="td"><StatusBadge status={dataset.status} /></td>
                        <td className="td">{dataset.latest_observation_period || "—"}</td>
                        <td className="td">{dataset.staleness_days === null ? "—" : `${dataset.staleness_days} d`}</td>
                        <td className="td">{dataset.cadence_days} d</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <Loading />
            )}
          </Section>

          <Section
            title="Schema contracts"
            description="Each dataset maps to a standardisation contract. Required columns are enforced at dataset level."
          >
            {schemas.data ? (
              <div className="grid grid-cols-1 gap-2 md:grid-cols-2">
                {Object.entries(schemas.data.schemas).map(([key, schema]: any) => (
                  <div key={key} className="rounded-lg border border-slate-200 p-3 text-xs">
                    <p className="font-semibold text-slate-800">{schema.label}</p>
                    <p className="mt-1 text-slate-500">Required: {schema.required_columns.join(", ")}</p>
                    <p className="text-slate-400">Optional: {schema.optional_columns.join(", ") || "—"}</p>
                  </div>
                ))}
              </div>
            ) : (
              <Loading />
            )}
          </Section>
        </div>

        <Section
          title="Lineage and provenance"
          description="Select a dataset to inspect curated observations, their transformations, raw source rows and the batch that produced them."
          actions={
            <select className="input w-64 text-xs" value={lineageDataset || ""} onChange={(event) => setLineageDataset(event.target.value || null)}>
              <option value="">Select a dataset…</option>
              {(datasets.data?.datasets || []).map((dataset: any) => (
                <option key={dataset.id} value={dataset.id}>{dataset.name}</option>
              ))}
            </select>
          }
        >
          {lineageDataset ? (
            lineage.loading ? (
              <Loading />
            ) : lineage.data ? (
              <div className="space-y-3">
                <p className="text-xs text-slate-500">
                  {lineage.data.count} curated observations · showing latest {lineage.data.sample?.length || 0}
                </p>
                {lineage.data.sample?.slice(0, 3).map((observation: any) => (
                  <div key={observation.id} className="rounded-xl border border-slate-200 p-3">
                    <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                      <span className="font-mono text-slate-500">{observation.id}</span>
                      <span className="font-semibold text-slate-800">
                        {observation.indicator_code} = {formatNumber(observation.value, 2)} {observation.unit_code}
                      </span>
                    </div>
                    <p className="mt-1 text-[11px] text-slate-500">
                      {observation.geography_name || "National"} · {observation.observation_period} · {observation.status_type}
                    </p>
                    <p className="text-[11px] text-slate-400">
                      source {observation.source_name} · dataset {observation.dataset_name} v
                      {observation.dataset_version_id} · job {observation.ingestion_job_id}
                    </p>
                    <div className="mt-2">
                      <p className="text-[11px] font-semibold text-slate-600">Transformations</p>
                      <ul className="mt-1 space-y-0.5 text-[11px] text-slate-500">
                        {observation.lineage?.transformations?.map((item: string) => <li key={item}>• {item}</li>)}
                      </ul>
                    </div>
                    <JsonBlock data={observation.lineage?.source_row} label="Original source row" />
                  </div>
                ))}
                <JsonBlock data={lineage.data.sample?.[0]} label="Full observation record (sample)" />
              </div>
            ) : null
          ) : (
            <EmptyState title="No dataset selected" message="Choose a dataset above to inspect provenance." />
          )}
        </Section>
      </div>
    </div>
  );
}
