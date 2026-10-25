import { CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

const DOT = { practice: "#A8A8AE", test: "#505761", real: "#111112" };
const MAX_TICKS = 8;
const KINDS = [[/^Practice /, "P"], [/^Extra practice /, "X"], [/^Driving test /, "T"], [/^Real calls /, "R"]];
const LEGEND = "P practice round · X extra practice · T driving test · R real calls (groups of 3)";

const Dot = ({ cx, cy, payload }) => <circle cx={cx} cy={cy} r={5} fill={DOT[payload.kind]} stroke="#fff" strokeWidth={2} />;

const withShort = (points) => {
  const seen = {};
  return points.map((p) => {
    const letter = (KINDS.find(([re]) => re.test(p.label)) || [null, "?"])[1];
    seen[letter] = (seen[letter] || 0) + 1;
    const full = letter === "P" ? p.label.replace(/^Practice /, "Practice round ") : p.label;
    return { ...p, short: `${letter}${seen[letter]}`, full };
  });
};

const thin = (labels) => {
  if (labels.length <= MAX_TICKS) return labels;
  const step = (labels.length - 1) / (MAX_TICKS - 1);
  return [...new Set(Array.from({ length: MAX_TICKS }, (_, i) => labels[Math.round(i * step)]))];
};

export const RateChart = ({ chart }) => {
  const { markers, calls_to_next_point: next } = chart;
  if (!chart.points.length) return <p className="mt-3 text-sm text-body" data-testid="chart-empty">No practice rounds or real calls yet.</p>;
  const points = withShort(chart.points);
  const short = Object.fromEntries(points.map((p) => [p.label, p.short]));
  const full = Object.fromEntries(points.map((p) => [p.label, p.full]));
  const marked = [...new Set(markers.filter((m) => m.label).map((m) => m.label))];
  return (
    <>
      <div className="mt-4 h-64 w-full" data-testid="rate-chart">
        <ResponsiveContainer>
          <LineChart data={points} margin={{ top: 16, right: 16, left: -16, bottom: 0 }}>
            <CartesianGrid stroke="#E6E8EB" vertical={false} />
            <XAxis dataKey="label" ticks={thin(points.map((p) => p.label))} interval={0} tickFormatter={(l) => short[l] || l} tickLine={false} axisLine={false}
              fontSize={11} fontFamily="Geist Mono, monospace" fill="#505761" />
            <YAxis domain={[0, 100]} tickFormatter={(v) => `${v}%`} fontSize={12} tickLine={false} axisLine={false} />
            <Tooltip labelFormatter={(l) => full[l] || l} formatter={(v, _n, p) => [`${v}% (${p.payload.detail})`, "Booking rate"]} />
            {marked.map((l) => <ReferenceLine key={l} x={l} stroke="#111112" strokeDasharray="4 4" label={marked.length <= 6 ? { value: "Lesson kept", position: "top", fontSize: 11, fill: "#505761" } : undefined} />)}
            <Line type="monotone" dataKey="rate" stroke="#111112" strokeWidth={1.5} dot={<Dot />} isAnimationActive={false} />
          </LineChart>
        </ResponsiveContainer>
      </div>
      <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-body">
        {Object.entries({ practice: "Practice", test: "Driving test", real: "Real calls" }).map(([k, v]) => (
          <span key={k} className="flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-full" style={{ background: DOT[k] }} />{v}</span>
        ))}
        <span className="flex items-center gap-1.5"><span className="h-3 border-l border-dashed border-ink" />Lesson kept</span>
        <span className="font-mono text-[11px] text-quiet" data-testid="chart-letter-legend">{LEGEND}</span>
        <span data-testid="chart-next-point">{next} more answered call{next === 1 ? "" : "s"} until the next point.</span>
      </div>
      <ul className="sr-only">{points.map((p) => <li key={p.label} data-testid={`chart-point-${p.label}`}>{p.full}: {p.rate}% ({p.detail})</li>)}</ul>
    </>
  );
};
