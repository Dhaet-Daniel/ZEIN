import { describe, expect, it, vi, beforeEach } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { OverviewPage } from "../pages/OverviewPage";

vi.mock("../components/ZambiaMap", () => ({ ZambiaMap: () => <div data-testid="map" /> }));
vi.mock("../components/Charts", () => ({ TrendChart: () => <div data-testid="chart" /> }));

const mockUseApi = vi.fn();
vi.mock("../lib/useApi", () => ({ useApi: (...args: unknown[]) => mockUseApi(...args) }));
vi.mock("../context/AuthContext", () => ({ useAuth: () => ({ token: "t", user: { role: "analyst" } }) }));

function renderPage() {
  return render(<MemoryRouter><OverviewPage /></MemoryRouter>);
}

const baseData = {
  executive_indicators: [
    { key: "national_production", label: "National production", value: 1000, unit: "tonnes", period: "2026-01", source: "MOA", definition: "def" },
    { key: "average_market_price", label: "Average market price", value: 12.5, unit: "ZMW/kg", period: "2026-01", source: "AMIS", definition: "def" },
  ],
  data_freshness: { summary: { current: 1 }, datasets: [] },
  map: { points: [] },
  relationships: { narrative: "n", links: [], chain: { chain_strength_index: 0.1 } },
  forecasts: [],
  trends: { production: { basis: "b", points: [{ period: "2026-01", value: 1 }] }, prices: { basis: "b", points: [{ period: "2026-01", value: 1 }] } },
  market: { comparability: { note: "note" }, latest_prices: [] },
  food_security: { risk_districts: [] },
  alerts: { alerts: [] },
  data_quality: { observations: 0, ingestion_jobs: 0, failed_jobs: 0, open_quality_issues: 0 },
  generated_at: "2026-12-10T00:00:00Z",
  demo_disclaimer: "demo",
};

describe("OverviewPage", () => {
  beforeEach(() => { mockUseApi.mockReset(); });

  it("shows loading state", () => {
    mockUseApi.mockReturnValue({ data: null, loading: true, error: null, reload: vi.fn() });
    renderPage();
    expect(screen.getByText(/Loading intelligence/i)).toBeInTheDocument();
  });

  it("shows empty/no-data states when datasets are empty", () => {
    mockUseApi.mockReturnValue({ data: baseData, loading: false, error: null, reload: vi.fn() });
    renderPage();
    expect(screen.getByText(/No completed forecast/i)).toBeInTheDocument();
    expect(screen.getByText(/No risk signals/i)).toBeInTheDocument();
    expect(screen.getByText(/No alerts/i)).toBeInTheDocument();
  });

  it("renders valid data", () => {
    mockUseApi.mockReturnValue({ data: baseData, loading: false, error: null, reload: vi.fn() });
    renderPage();
    expect(screen.getByText("National production")).toBeInTheDocument();
    expect(screen.getByText("Average market price")).toBeInTheDocument();
  });

  it("shows error and retries", async () => {
    const reload = vi.fn();
    mockUseApi.mockReturnValue({ data: null, loading: false, error: "Request failed (500)", reload });
    renderPage();
    expect(screen.getByText(/Something went wrong/i)).toBeInTheDocument();
    screen.getByRole("button", { name: /retry/i }).click();
    expect(reload).toHaveBeenCalled();
  });

  it("does not render stale data when error is present", () => {
    mockUseApi.mockReturnValue({ data: null, loading: false, error: "Network down", reload: vi.fn() });
    renderPage();
    expect(screen.queryByText("National production")).not.toBeInTheDocument();
    expect(screen.getByText("Network down")).toBeInTheDocument();
  });

  it("renders zero values distinctly (not as missing)", () => {
    const data = { ...baseData, executive_indicators: [{ ...baseData.executive_indicators[0], value: 0, unit: "tonnes" }] };
    mockUseApi.mockReturnValue({ data, loading: false, error: null, reload: vi.fn() });
    renderPage();
    expect(screen.getAllByText("0").length).toBeGreaterThan(0);
  });
});
