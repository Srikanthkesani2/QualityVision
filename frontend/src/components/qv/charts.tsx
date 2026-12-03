import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { EmptyState } from "./kit";

const COLORS = ["var(--lime)", "var(--cyan)", "var(--amber)", "var(--signal)", "var(--muted-foreground)"];
const tip = { background: "var(--surface)", border: "1px solid var(--border)", borderRadius: 2, fontSize: 12 };
const axis = { stroke: "var(--muted-foreground)", fontSize: 10, fontFamily: "var(--font-mono)" };

export function DistBars({ data }: { data: { name: string; value: number }[] }) {
  if (!data.length) return <EmptyState title="No data yet" />;
  const total = data.reduce((a, b) => a + b.value, 0) || 1;
  return (
    <ul className="space-y-3">
      {data.map((d, i) => (
        <li key={d.name}>
          <div className="mb-1 flex justify-between text-xs">
            <span className="capitalize">{d.name.replace(/_/g, " ")}</span>
            <span className="font-mono text-muted-foreground">{d.value}</span>
          </div>
          <div className="h-1.5 bg-muted">
            <div className="h-full transition-[width] duration-700" style={{ width: `${(d.value / total) * 100}%`, background: COLORS[i % COLORS.length] }} />
          </div>
        </li>
      ))}
    </ul>
  );
}

export function Trend({ data }: { data: { date: string; count: number }[] }) {
  if (!data.length) return <EmptyState title="No inspection activity yet" />;
  return (
    <div className="h-56">
      <ResponsiveContainer>
        <AreaChart data={data} margin={{ left: -20, right: 8, top: 8 }}>
          <defs>
            <linearGradient id="qvTrend" x1="0" x2="0" y1="0" y2="1">
              <stop offset="0%" stopColor="var(--lime)" stopOpacity={0.35} />
              <stop offset="100%" stopColor="var(--lime)" stopOpacity={0} />
            </linearGradient>
          </defs>
          <CartesianGrid stroke="var(--border)" strokeDasharray="2 4" vertical={false} />
          <XAxis dataKey="date" tick={axis} tickLine={false} axisLine={false} />
          <YAxis allowDecimals={false} tick={axis} tickLine={false} axisLine={false} />
          <Tooltip contentStyle={tip} />
          <Area type="monotone" dataKey="count" stroke="var(--lime)" strokeWidth={1.5} fill="url(#qvTrend)" animationDuration={900} />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}

export function Columns({ data }: { data: { name: string; value: number }[] }) {
  if (!data.length) return <EmptyState title="Not available" />;
  return (
    <div className="h-56">
      <ResponsiveContainer>
        <BarChart data={data} margin={{ left: -20, right: 8, top: 8 }}>
          <CartesianGrid stroke="var(--border)" strokeDasharray="2 4" vertical={false} />
          <XAxis dataKey="name" tick={axis} tickLine={false} axisLine={false} />
          <YAxis tick={axis} tickLine={false} axisLine={false} />
          <Tooltip contentStyle={tip} cursor={{ fill: "var(--accent)" }} />
          <Bar dataKey="value" animationDuration={800}>
            {data.map((_, i) => <Cell key={i} fill={COLORS[i % COLORS.length]} />)}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
