"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

const weeklyData = [
  { day: "Mon", matches: 14, applied: 4 },
  { day: "Tue", matches: 18, applied: 6 },
  { day: "Wed", matches: 12, applied: 3 },
  { day: "Thu", matches: 22, applied: 8 },
  { day: "Fri", matches: 19, applied: 7 },
  { day: "Sat", matches: 8, applied: 2 },
  { day: "Sun", matches: 6, applied: 1 },
];

export function WeeklyActivityChart() {
  return (
    <ResponsiveContainer width="100%" height={290}>
      <BarChart data={weeklyData}>
        <CartesianGrid strokeDasharray="4 4" stroke="hsl(var(--border))" />
        <XAxis dataKey="day" tickLine={false} axisLine={false} />
        <YAxis tickLine={false} axisLine={false} />
        <Tooltip
          contentStyle={{
            borderRadius: 12,
            border: "1px solid hsl(var(--border))",
            background: "hsl(var(--card))",
            color: "hsl(var(--foreground))",
          }}
        />
        <Bar dataKey="matches" fill="hsl(var(--primary))" radius={[6, 6, 0, 0]} />
        <Bar dataKey="applied" fill="hsl(var(--accent))" radius={[6, 6, 0, 0]} />
      </BarChart>
    </ResponsiveContainer>
  );
}
