export const DEMO_COMMODITIES = [
  { code: "MAIZE", name: "Maize" },
  { code: "GROUNDNUT", name: "Groundnut" },
  { code: "SOYA", name: "Soya" },
];

export function formatNumber(value: number | null | undefined, digits = 0): string {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "—";
  return Number(value).toLocaleString("en-US", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}

export function formatPct(value: number | null | undefined, digits = 1): string {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "—";
  return `${Number(value).toFixed(digits)}%`;
}

export function formatSigned(value: number | null | undefined, digits = 0): string {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "—";
  const number = Number(value);
  return `${number >= 0 ? "+" : ""}${formatNumber(number, digits)}`;
}

export function titleCase(value: string | null | undefined): string {
  if (!value) return "—";
  return String(value)
    .replace(/[_-]+/g, " ")
    .replace(/\b\w/g, (character) => character.toUpperCase());
}

export function formatDate(value: string | null | undefined): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return String(value);
  return date.toLocaleDateString("en-GB", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  });
}

export function formatDateTime(value: string | null | undefined): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return String(value);
  return date.toLocaleString("en-GB", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function shortHash(value: string | null | undefined, length = 14): string {
  if (!value) return "—";
  return value.length > length ? `${value.slice(0, length)}…` : value;
}

export function groupSum<T extends { period: string; value: number }>(rows: T[]): { period: string; value: number }[] {
  const map = new Map<string, number>();
  for (const row of rows) {
    map.set(row.period, (map.get(row.period) || 0) + Number(row.value || 0));
  }
  return [...map.entries()]
    .map(([period, value]) => ({ period, value }))
    .sort((a, b) => a.period.localeCompare(b.period));
}

export function groupMean<T extends { period: string; value: number }>(rows: T[]): { period: string; value: number }[] {
  const map = new Map<string, { sum: number; count: number }>();
  for (const row of rows) {
    const entry = map.get(row.period) || { sum: 0, count: 0 };
    entry.sum += Number(row.value || 0);
    entry.count += 1;
    map.set(row.period, entry);
  }
  return [...map.entries()]
    .map(([period, entry]) => ({ period, value: entry.sum / Math.max(1, entry.count) }))
    .sort((a, b) => a.period.localeCompare(b.period));
}
