import type { ReactNode } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

export type Series = {
  key: string;
  label: string;
  color: string;
  dashed?: boolean;
  width?: number;
};

const AXIS = { fontSize: 11, fill: "#64748b" };

function compact(value: any): string {
  const number = Number(value);
  if (!Number.isFinite(number)) return "—";
  if (Math.abs(number) >= 1_000_000) return `${(number / 1_000_000).toFixed(2)}M`;
  if (Math.abs(number) >= 1_000) return `${(number / 1_000).toFixed(1)}k`;
  return number.toLocaleString("en-US", { maximumFractionDigits: 2 });
}

function ChartFrame({
  ariaLabel,
  children,
  height,
}: {
  ariaLabel: string;
  children: ReactNode;
  height: number;
}) {
  return (
    <div
      role="group"
      aria-label={ariaLabel}
      style={{ width: "100%", height }}
      className="focus-within:rounded-lg focus-within:ring-2 focus-within:ring-brand-400"
    >
      {children}
    </div>
  );
}

export function TrendChart({
  data,
  series,
  xKey = "period",
  height = 260,
  unit,
  yFormatter,
  ariaLabel,
}: {
  data: any[];
  series: Series[];
  xKey?: string;
  height?: number;
  unit?: string;
  yFormatter?: (value: number) => string;
  ariaLabel?: string;
}) {
  const label =
    ariaLabel ||
    `Line chart of ${series.map((item) => item.label).join(" and ")} over ${xKey}`;
  return (
    <ChartFrame ariaLabel={label} height={height}>
      <ResponsiveContainer>
        <LineChart
          accessibilityLayer
          data={data}
          margin={{ top: 8, right: 14, left: 0, bottom: 0 }}
        >
          <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
          <XAxis dataKey={xKey} tick={AXIS} tickLine={false} axisLine={{ stroke: "#e2e8f0" }} minTickGap={26} />
          <YAxis
            tick={AXIS}
            tickLine={false}
            axisLine={false}
            width={58}
            tickFormatter={(value) => (yFormatter ? yFormatter(value) : compact(value))}
          />
          <Tooltip
            contentStyle={{ borderRadius: 8, borderColor: "#e2e8f0", fontSize: 12 }}
            formatter={(value: any, name: any) => [
              `${yFormatter ? yFormatter(Number(value)) : compact(value)}${unit ? ` ${unit}` : ""}`,
              name,
            ]}
          />
          <Legend wrapperStyle={{ fontSize: 12, paddingTop: 8 }} />
          {series.map((item) => (
            <Line
              key={item.key}
              type="monotone"
              dataKey={item.key}
              name={item.label}
              stroke={item.color}
              strokeWidth={item.width || 2}
              strokeDasharray={item.dashed ? "5 4" : undefined}
              dot={false}
              activeDot={{ r: 3 }}
              connectNulls
            />
          ))}
        </LineChart>
      </ResponsiveContainer>
    </ChartFrame>
  );
}

export function CategoryBarChart({
  data,
  xKey,
  barKey,
  label,
  color = "#059669",
  height = 240,
  unit,
  ariaLabel,
}: {
  data: any[];
  xKey: string;
  barKey: string;
  label: string;
  color?: string;
  height?: number;
  unit?: string;
  ariaLabel?: string;
}) {
  return (
    <ChartFrame
      ariaLabel={ariaLabel || `Bar chart of ${label} by ${xKey}`}
      height={height}
    >
      <ResponsiveContainer>
        <BarChart
          accessibilityLayer
          data={data}
          margin={{ top: 8, right: 14, left: 0, bottom: 0 }}
        >
          <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
          <XAxis dataKey={xKey} tick={AXIS} tickLine={false} axisLine={{ stroke: "#e2e8f0" }} interval={0} angle={-20} textAnchor="end" height={54} />
          <YAxis tick={AXIS} tickLine={false} axisLine={false} width={58} tickFormatter={compact} />
          <Tooltip
            contentStyle={{ borderRadius: 8, borderColor: "#e2e8f0", fontSize: 12 }}
            formatter={(value: any) => [`${compact(value)}${unit ? ` ${unit}` : ""}`, label]}
          />
          <Bar dataKey={barKey} name={label} fill={color} radius={[4, 4, 0, 0]} />
        </BarChart>
      </ResponsiveContainer>
    </ChartFrame>
  );
}
