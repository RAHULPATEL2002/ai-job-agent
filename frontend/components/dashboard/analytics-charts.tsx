"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

interface AnalyticsChartsProps {
  applications: { status: string; count: number }[];
  conversion: { name: string; value: number }[];
}

const weeklyTrend = [
  { week: "W1", applications: 8, interviews: 2, offers: 1 },
  { week: "W2", applications: 11, interviews: 3, offers: 1 },
  { week: "W3", applications: 9, interviews: 4, offers: 2 },
  { week: "W4", applications: 14, interviews: 5, offers: 3 },
];

const colors = ["#0ea5e9", "#eab308", "#22c55e", "#ef4444", "#6366f1"];

export function AnalyticsCharts({ applications, conversion }: AnalyticsChartsProps) {
  return (
    <div className="grid gap-4 xl:grid-cols-2">
      <div className="surface p-4">
        <p className="mb-3 text-sm font-medium">Status Distribution</p>
        <ResponsiveContainer width="100%" height={250}>
          <BarChart data={applications}>
            <CartesianGrid strokeDasharray="4 4" stroke="hsl(var(--border))" />
            <XAxis dataKey="status" tickLine={false} axisLine={false} />
            <YAxis tickLine={false} axisLine={false} />
            <Tooltip
              contentStyle={{
                borderRadius: 12,
                border: "1px solid hsl(var(--border))",
                background: "hsl(var(--card))",
              }}
            />
            <Bar dataKey="count" fill="hsl(var(--primary))" radius={[6, 6, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </div>

      <div className="surface p-4">
        <p className="mb-3 text-sm font-medium">Conversion Funnel</p>
        <ResponsiveContainer width="100%" height={250}>
          <PieChart>
            <Pie data={conversion} dataKey="value" nameKey="name" outerRadius={90} label>
              {conversion.map((_, index) => (
                <Cell key={index} fill={colors[index % colors.length]} />
              ))}
            </Pie>
            <Tooltip />
          </PieChart>
        </ResponsiveContainer>
      </div>

      <div className="surface p-4 xl:col-span-2">
        <p className="mb-3 text-sm font-medium">Monthly Trend</p>
        <ResponsiveContainer width="100%" height={260}>
          <LineChart data={weeklyTrend}>
            <CartesianGrid strokeDasharray="4 4" stroke="hsl(var(--border))" />
            <XAxis dataKey="week" tickLine={false} axisLine={false} />
            <YAxis tickLine={false} axisLine={false} />
            <Tooltip />
            <Line dataKey="applications" stroke="#0ea5e9" strokeWidth={2} />
            <Line dataKey="interviews" stroke="#eab308" strokeWidth={2} />
            <Line dataKey="offers" stroke="#22c55e" strokeWidth={2} />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
