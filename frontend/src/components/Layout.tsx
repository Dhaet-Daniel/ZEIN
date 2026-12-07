import { useState, type ReactNode } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { DemoBanner } from "./ui";

const ICONS: Record<string, ReactNode> = {
  overview: (
    <>
      <rect x="3" y="3" width="7" height="7" rx="1.5" />
      <rect x="14" y="3" width="7" height="7" rx="1.5" />
      <rect x="3" y="14" width="7" height="7" rx="1.5" />
      <rect x="14" y="14" width="7" height="7" rx="1.5" />
    </>
  ),
  farm: (
    <>
      <path d="M12 21V9" />
      <path d="M12 12c0-4 3-6 7-6 0 4-3 7-7 7Z" />
      <path d="M12 16c0-3-2.5-5-6-5 0 3 2.5 6 6 6Z" />
    </>
  ),
  market: (
    <>
      <path d="M4 19V5" />
      <path d="M4 19h16" />
      <path d="m7 15 4-5 3 3 5-7" />
    </>
  ),
  relationships: (
    <>
      <circle cx="6" cy="12" r="2.5" />
      <circle cx="18" cy="6" r="2.5" />
      <circle cx="18" cy="18" r="2.5" />
      <path d="M8.5 11 15.5 7M8.5 13l7 4" />
    </>
  ),
  forecast: (
    <>
      <path d="M4 17l5-5 3 3 6-8" />
      <path d="M15 7h4v4" />
    </>
  ),
  alerts: (
    <>
      <path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9" />
      <path d="M10 21h4" />
    </>
  ),
  data: (
    <>
      <ellipse cx="12" cy="5" rx="8" ry="3" />
      <path d="M4 5v6c0 1.7 3.6 3 8 3s8-1.3 8-3V5" />
      <path d="M4 11v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6" />
    </>
  ),
};

function Icon({ name }: { name: keyof typeof ICONS }) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.7}
      strokeLinecap="round"
      strokeLinejoin="round"
      className="h-[18px] w-[18px]"
      aria-hidden
    >
      {ICONS[name]}
    </svg>
  );
}

type NavItem = { to: string; label: string; icon: keyof typeof ICONS };

const INTELLIGENCE: NavItem[] = [
  { to: "/overview", label: "Overview", icon: "overview" },
  { to: "/farmchain", label: "FarmChain", icon: "farm" },
  { to: "/marketpulse", label: "MarketPulse", icon: "market" },
  { to: "/relationships", label: "Economic Relationships", icon: "relationships" },
  { to: "/forecasts", label: "Forecasts & Scenarios", icon: "forecast" },
];

const OPERATIONS: NavItem[] = [
  { to: "/alerts", label: "Alerts & Reports", icon: "alerts" },
  { to: "/data-integration", label: "Data Integration", icon: "data" },
];

const TITLES: Record<string, string> = {
  "/overview": "National Overview",
  "/farmchain": "FarmChain Intelligence",
  "/marketpulse": "MarketPulse Intelligence",
  "/relationships": "Economic Relationship Engine",
  "/forecasts": "Forecasts & Evaluation",
  "/alerts": "Alerts & Reports",
  "/data-integration": "Data Integration & Governance",
};

function NavSection({ title, items, onNavigate }: { title: string; items: NavItem[]; onNavigate: () => void }) {
  return (
    <div className="mt-6">
      <p className="px-3 text-[10px] font-bold uppercase tracking-[0.16em] text-slate-500">{title}</p>
      <nav className="mt-2 space-y-1">
        {items.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            onClick={onNavigate}
            className={({ isActive }) =>
              `flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition ${
                isActive
                  ? "bg-brand-500/15 text-brand-200 ring-1 ring-brand-500/30"
                  : "text-slate-300 hover:bg-white/5 hover:text-white"
              }`
            }
          >
            <Icon name={item.icon} />
            {item.label}
          </NavLink>
        ))}
      </nav>
    </div>
  );
}

export function Layout() {
  const { user, logout } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const [mobileOpen, setMobileOpen] = useState(false);

  const pageTitle = TITLES[location.pathname] || "ZEIN";

  function handleLogout() {
    logout();
    navigate("/login");
  }

  const sidebar = (
    <div className="flex h-full flex-col bg-ink-950 text-white">
      <div className="flex items-center gap-3 px-4 py-5">
        <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-brand-500 text-lg font-black text-ink-950">
          Z
        </div>
        <div>
          <p className="text-base font-bold tracking-tight">ZEIN</p>
          <p className="text-[10px] uppercase tracking-[0.14em] text-slate-400">Economic Intelligence</p>
        </div>
      </div>
      <div className="mx-4 rounded-lg border border-white/10 bg-white/5 px-3 py-2">
        <p className="text-[10px] uppercase tracking-wide text-slate-400">Zambia</p>
        <p className="text-sm font-semibold text-slate-100">Decision Intelligence Network</p>
      </div>
      <div className="flex-1 overflow-y-auto px-2 pb-4">
        <NavSection title="Intelligence" items={INTELLIGENCE} onNavigate={() => setMobileOpen(false)} />
        <NavSection title="Operations" items={OPERATIONS} onNavigate={() => setMobileOpen(false)} />
      </div>
      <div className="border-t border-white/10 px-4 py-3">
        <p className="text-xs font-semibold text-slate-200">{user?.display_name}</p>
        <p className="text-[11px] text-slate-400">{user?.role_label}</p>
        <p className="mt-1 text-[10px] text-slate-500">MVP · v0.1 · synthetic demo</p>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen bg-slate-100">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-[60] focus:rounded-lg focus:bg-ink-950 focus:px-4 focus:py-2 focus:text-sm focus:font-semibold focus:text-white"
      >
        Skip to main content
      </a>
      <aside className="fixed inset-y-0 left-0 z-40 hidden w-64 lg:block">{sidebar}</aside>

      {mobileOpen ? (
        <div className="fixed inset-0 z-50 lg:hidden">
          <div className="absolute inset-0 bg-ink-950/60" onClick={() => setMobileOpen(false)} />
          <aside className="absolute inset-y-0 left-0 w-64 shadow-2xl">{sidebar}</aside>
        </div>
      ) : null}

      <div className="lg:pl-64">
        <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/90 backdrop-blur">
          <div className="flex items-center justify-between gap-3 px-4 py-3 lg:px-8">
            <div className="flex items-center gap-3">
              <button
                type="button"
                className="btn-ghost px-2 py-1.5 lg:hidden"
                onClick={() => setMobileOpen(true)}
                aria-label="Open navigation"
              >
                <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth={2}>
                  <path d="M4 6h16M4 12h16M4 18h16" />
                </svg>
              </button>
              <div>
                <p className="text-[10px] font-semibold uppercase tracking-[0.16em] text-brand-700">Government Dashboard</p>
                <h1 className="text-lg font-bold leading-tight text-ink-950">{pageTitle}</h1>
              </div>
            </div>
            <div className="flex items-center gap-3">
              <div className="hidden text-right sm:block">
                <p className="text-sm font-semibold text-slate-800">{user?.email}</p>
                <p className="text-[11px] text-slate-500">{user?.role_label}</p>
              </div>
              <span className="flex h-9 w-9 items-center justify-center rounded-full bg-ink-900 text-sm font-bold text-white">
                {user?.display_name?.slice(0, 1) || "U"}
              </span>
              <button type="button" onClick={handleLogout} className="btn-ghost no-print px-2.5 py-1.5 text-xs">
                Sign out
              </button>
            </div>
          </div>
        </header>

        <DemoBanner />
        <main id="main-content" tabIndex={-1} className="mx-auto max-w-[1440px] px-4 py-6 outline-none lg:px-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
