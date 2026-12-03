"use client";

import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

const colors = ["#3975e8", "#12a581", "#9a6be8", "#ef9f45", "#8392a8"];

export function ReturnsChart({
  data,
  series,
  format = "return",
}: {
  data: Array<Record<string, string | number>>;
  series: Array<{ key: string; label: string }>;
  format?: "return" | "equity";
}) {
  const formatter = (value: number) =>
    format === "equity" ? `${((value - 1) * 100).toFixed(1)}%` : `${(value * 100).toFixed(2)}%`;

  return (
    <div className="chart-wrap">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data} margin={{ top: 8, right: 12, left: -18, bottom: 0 }}>
          <CartesianGrid stroke="#edf0f5" strokeDasharray="3 5" vertical={false} />
          <XAxis
            dataKey="timestamp"
            axisLine={false}
            tickLine={false}
            tick={{ fill: "#8792a2", fontSize: 11 }}
            minTickGap={34}
            tickFormatter={(value: string) => value.slice(5)}
          />
          <YAxis
            axisLine={false}
            tickLine={false}
            tick={{ fill: "#8792a2", fontSize: 11 }}
            tickFormatter={formatter}
            width={54}
          />
          <Tooltip
            contentStyle={{
              border: "1px solid #e8edf4",
              borderRadius: 12,
              boxShadow: "0 8px 24px rgba(28, 43, 69, .08)",
              fontSize: 12,
            }}
            labelStyle={{ color: "#657187", marginBottom: 5 }}
            formatter={(value) => [formatter(Number(value)), ""]}
          />
          {series.length > 1 && (
            <Legend
              verticalAlign="top"
              align="right"
              height={32}
              iconType="circle"
              iconSize={7}
              wrapperStyle={{ fontSize: 11, color: "#657187" }}
            />
          )}
          {series.map((item, index) => (
            <Line
              key={item.key}
              name={item.label}
              type="monotone"
              dataKey={item.key}
              stroke={colors[index % colors.length]}
              strokeWidth={2}
              dot={false}
              activeDot={{ r: 4, strokeWidth: 0 }}
              connectNulls
            />
          ))}
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
