import { useState, type FormEvent } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

const DEMO_ACCOUNTS = [
  { label: "Analyst", email: "analyst@zein.gov.zm", password: "Analyst123!", role: "Explore & drill down" },
  { label: "Decision Maker", email: "decision@zein.gov.zm", password: "Decision123!", role: "National overview" },
  { label: "Model Analyst", email: "modeler@zein.gov.zm", password: "Model123!", role: "Run forecasts" },
  { label: "Data Steward", email: "steward@agriculture.gov.zm", password: "Steward123!", role: "Ingest data" },
  { label: "Administrator", email: "admin@zein.gov.zm", password: "Admin123!", role: "Full demo controls" },
  { label: "Auditor", email: "auditor@zein.gov.zm", password: "Auditor123!", role: "Read-only audit" },
];

export function LoginPage() {
  const { token, login } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("analyst@zein.gov.zm");
  const [password, setPassword] = useState("Analyst123!");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  if (token) return <Navigate to="/overview" replace />;

  async function runLogin(nextEmail: string, nextPassword: string) {
    setLoading(true);
    setError(null);
    try {
      await login(nextEmail, nextPassword);
      navigate("/overview");
    } catch (err: any) {
      setError(err?.message || "Login failed");
    } finally {
      setLoading(false);
    }
  }

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    void runLogin(email, password);
  }

  return (
    <div className="grid min-h-screen lg:grid-cols-[1.05fr_1fr]">
      <div className="relative hidden overflow-hidden bg-ink-950 p-12 text-white lg:flex lg:flex-col lg:justify-between">
        <div className="absolute -right-24 -top-24 h-96 w-96 rounded-full bg-brand-500/20 blur-3xl" />
        <div className="absolute -bottom-24 left-10 h-80 w-80 rounded-full bg-sky-500/10 blur-3xl" />
        <div className="relative">
          <div className="flex items-center gap-3">
            <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-brand-500 text-2xl font-black text-ink-950">
              Z
            </div>
            <div>
              <p className="text-2xl font-bold tracking-tight">ZEIN</p>
              <p className="text-xs uppercase tracking-[0.2em] text-slate-400">Zambia Economic Intelligence Network</p>
            </div>
          </div>

          <h2 className="mt-14 max-w-xl text-4xl font-bold leading-tight tracking-tight">
            Fragmented information, <span className="text-brand-400">coordinated decisions.</span>
          </h2>
          <p className="mt-5 max-w-lg text-sm leading-relaxed text-slate-300">
            ZEIN is an intelligence layer above existing institutional systems. It integrates
            agriculture and market information, preserves provenance, and explains cross-sector
            relationships so decision-makers can see not just what happened — but why, and what may
            happen next.
          </p>

          <div className="mt-10 grid max-w-xl gap-3">
            {[
              "Integration, not replacement — source systems remain authoritative.",
              "Evidence and provenance on every observation, relationship and forecast.",
              "Human accountability: ZEIN informs; authorised people decide.",
            ].map((line) => (
              <div key={line} className="flex gap-3 rounded-xl border border-white/10 bg-white/5 px-4 py-3">
                <span className="mt-1 h-2 w-2 shrink-0 rounded-full bg-brand-400" />
                <p className="text-sm text-slate-200">{line}</p>
              </div>
            ))}
          </div>
        </div>

        <p className="relative text-xs text-slate-500">
          MVP demonstration · synthetic data only · not official Zambian statistics
        </p>
      </div>

      <div className="flex items-center justify-center bg-slate-100 p-6">
        <div className="w-full max-w-md">
          <div className="mb-6 lg:hidden">
            <div className="flex items-center gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-brand-500 text-lg font-black text-ink-950">
                Z
              </div>
              <div>
                <p className="text-lg font-bold">ZEIN</p>
                <p className="text-[10px] uppercase tracking-wider text-slate-500">Economic Intelligence</p>
              </div>
            </div>
          </div>

          <div className="card p-6">
            <h1 className="text-xl font-bold tracking-tight text-ink-950">Sign in</h1>
            <p className="mt-1 text-sm text-slate-500">Use a demo account to explore the MVP workflow.</p>

            <form onSubmit={handleSubmit} className="mt-5 space-y-4">
              <label className="block">
                <span className="label">Email</span>
                <input
                  className="input mt-1"
                  type="email"
                  value={email}
                  onChange={(event) => setEmail(event.target.value)}
                  autoComplete="username"
                  required
                />
              </label>
              <label className="block">
                <span className="label">Password</span>
                <input
                  className="input mt-1"
                  type="password"
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  autoComplete="current-password"
                  required
                />
              </label>
              {error ? (
                <p className="rounded-lg bg-rose-50 px-3 py-2 text-sm text-rose-700 ring-1 ring-rose-200">{error}</p>
              ) : null}
              <button type="submit" className="btn-primary w-full" disabled={loading}>
                {loading ? "Signing in…" : "Sign in"}
              </button>
            </form>
          </div>

          <div className="mt-5">
            <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">Demo accounts</p>
            <div className="grid grid-cols-2 gap-2">
              {DEMO_ACCOUNTS.map((account) => (
                <button
                  key={account.email}
                  type="button"
                  onClick={() => void runLogin(account.email, account.password)}
                  disabled={loading}
                  className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-left transition hover:border-brand-300 hover:bg-brand-50 disabled:opacity-60"
                >
                  <p className="text-xs font-bold text-slate-800">{account.label}</p>
                  <p className="text-[10px] text-slate-500">{account.role}</p>
                </button>
              ))}
            </div>
          </div>

          <p className="mt-5 text-center text-[11px] leading-relaxed text-slate-400">
            Demo credentials are published for the competition prototype only. All data is
            synthetic and no institutional agreement is implied.
          </p>
        </div>
      </div>
    </div>
  );
}
