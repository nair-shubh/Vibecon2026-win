import { CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

const DOT = { practice: "#94a3b8", test: "#f59e0b", real: "#0f766e" };

const Dot = ({ cx, cy, payload }) => <circle cx={cx} cy={cy} r={6} fill={DOT[payload.kind]} stroke="#fff" strokeWidth={2} />;

export const RateChart = ({ chart }) => {
  const { points, markers, calls_to_next_point: next } = chart;
  if (!points.length) return <p className="mt-3 text-sm text-slate-500" data-testid="chart-empty">No practice rounds or real calls yet.</p>;
  const marked = [...new Set(markers.filter((m) => m.label).map((m) => m.label))];
  return (
    <>
      <div className="mt-4 h-64 w-full" data-testid="rate-chart">
        <ResponsiveContainer>
          <LineChart data={points} margin={{ top: 16, right: 16, left: -16, bottom: 0 }}>
            <CartesianGrid stroke="#f1f5f9" vertical={false} />
            <XAxis dataKey="label" tickLine={false} axisLine={false} fontSize={11} interval={0} angle={-15} textAnchor="end" height={48} />
            <YAxis domain={[0, 100]} tickFormatter={(v) => `${v}%`} fontSize={12} tickLine={false} axisLine={false} />
            <Tooltip formatter={(v, _n, p) => [`${v}% (${p.payload.detail})`, "Booking rate"]} />
            {marked.map((l) => <ReferenceLine key={l} x={l} stroke="#0f766e" strokeDasharray="4 4" label={{ value: "Lesson kept", position: "top", fontSize: 11, fill: "#0f766e" }} />)}
            <Line type="monotone" dataKey="rate" stroke="#334155" strokeWidth={2} dot={<Dot />} isAnimationActive={false} />
          </LineChart>
        </ResponsiveContainer>
      </div>
      <div className="mt-2 flex flex-wrap gap-4 text-xs text-slate-500">
        {Object.entries({ practice: "Practice", test: "Driving test", real: "Real calls (groups of 3)" }).map(([k, v]) => (
          <span key={k} className="flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-full" style={{ background: DOT[k] }} />{v}</span>
        ))}
        <span data-testid="chart-next-point">{next} more answered call{next === 1 ? "" : "s"} until the next point.</span>
      </div>
      <ul className="sr-only">{points.map((p) => <li key={p.label} data-testid={`chart-point-${p.label}`}>{p.label}: {p.rate}% ({p.detail})</li>)}</ul>
    </>
  );
};
