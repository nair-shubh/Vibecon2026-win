import { useState } from "react";
import { PhoneIncoming, Bot, UserCheck, Clock, Ban, BadgeDollarSign } from "lucide-react";
import { Mono, Example, useLoop } from "./kit";

const short = (p, i, pts) => {
  const k = p.kind === "test" ? "T" : p.kind === "real" ? "R" : "P";
  return k + pts.slice(0, i + 1).filter((x) => (x.kind === "test" ? "T" : x.kind === "real" ? "R" : "P") === k).length;
};

export const LearningChart = ({ data }) => {
  const [ref, t] = useLoop(12000, 0.2);
  const [hover, setHover] = useState(null);
  const pts = data?.chart?.points?.slice(-12) || [];
  const W = 560, H = 240, P = 28;
  const xy = pts.map((p, i) => [P + (i * (W - 2 * P)) / Math.max(1, pts.length - 1), H - P - ((p.rate || 0) / 100) * (H - 2 * P)]);
  const marks = (data?.film?.lessons || []).map((l) => {
    const i = pts.findIndex((p) => l.at && p.at && p.at >= l.at);
    return { ...l, i: i < 0 ? pts.length - 1 : i };
  }).filter((m, k, arr) => arr.findIndex((x) => x.i === m.i) === k).slice(0, 4);
  if (pts.length < 2) return null;
  const d = xy.map(([x, y], i) => `${i ? "L" : "M"}${x},${y}`).join(" ");
  return (
    <div ref={ref} className="relative h-full w-full" data-testid="visual-learning-chart">
      <svg viewBox={`0 0 ${W} ${H}`} className="h-full w-full overflow-visible">
        {[0, 50, 100].map((v) => <g key={v}><line x1={P} x2={W - P} y1={H - P - (v / 100) * (H - 2 * P)} y2={H - P - (v / 100) * (H - 2 * P)} stroke="rgb(232,235,237)" /><text x={0} y={H - P - (v / 100) * (H - 2 * P) + 4} fontSize="10" fill="rgb(168,168,174)" fontFamily="Geist Mono">{v}%</text></g>)}
        <path d={d} fill="none" stroke="rgb(17,17,18)" strokeWidth="2" pathLength="1" strokeDasharray="1" strokeDashoffset={t > 0 && t < 600 ? 1 : 0} style={{ transition: "stroke-dashoffset 1.6s ease-out" }} />
        {xy.map(([x, y], i) => <g key={i}><circle cx={x} cy={y} r="3" fill="white" stroke="rgb(17,17,18)" strokeWidth="1.5" /><text x={x} y={H - 6} fontSize="10" textAnchor="middle" fill="rgb(99,109,122)" fontFamily="Geist Mono">{short(pts[i], i, pts)}</text></g>)}
        {marks.map((m, k) => {
          const [x, y] = xy[m.i];
          return <g key={k} onMouseEnter={() => setHover(k)} onMouseLeave={() => setHover(null)} className="cursor-pointer" data-testid={`lesson-marker-${k}`}>
            <line x1={x} x2={x} y1={y - 8} y2={P - 6} stroke="rgb(216,129,62)" strokeDasharray="2 3" />
            <circle cx={x} cy={P - 10} r="7" fill="rgb(241,184,140)" />
            <text x={x} y={P - 7} fontSize="9" textAnchor="middle" fill="rgb(17,17,18)" fontFamily="Geist Mono">L</text>
          </g>;
        })}
      </svg>
      {hover !== null && (
        <div className="absolute left-1/2 top-0 max-w-[280px] -translate-x-1/2 rounded-md border border-[rgb(222,226,230)] bg-white p-3 text-[12px] text-[rgb(17,17,18)]" data-testid="lesson-tooltip">
          <Mono className="text-[rgb(150,84,36)]">Lesson kept</Mono><p className="mt-1">{marks[hover].text}</p>
        </div>
      )}
    </div>
  );
};

export const Callback = () => (
  <div className="flex h-full flex-col" data-testid="visual-callback">
    <div className="flex items-center justify-between"><Mono className="text-white/50">Incoming callback</Mono><Example dark /></div>
    <div className="relative mx-auto my-auto grid h-28 w-28 place-items-center">
      {[0, 1].map((i) => <span key={i} className="lp-dot absolute inset-0 rounded-full border border-white/20" style={{ transform: `scale(${1 + i * 0.35})`, animationDelay: `${i * 300}ms` }} />)}
      <span className="grid h-16 w-16 place-items-center rounded-full bg-white text-[rgb(17,17,18)]"><PhoneIncoming className="h-6 w-6" /></span>
    </div>
    <div className="rounded-lg bg-white/[0.06] p-3">
      <p className="text-[13px] text-white">Sarah K. is calling back</p>
      <p className="mt-0.5 text-[12px] text-white/55">Last call: asked about a leak, offered Tue 9am</p>
    </div>
  </div>
);

const SAFE = [[Bot, "Always says she's an AI and the call is recorded"], [UserCheck, "Only calls people who agreed"], [Clock, "8am–9pm in their time"], [Ban, '"Stop" means never again'], [BadgeDollarSign, "Never invents a price"]];
export const Safety = () => (
  <ul className="grid h-full grid-cols-1 gap-4 sm:grid-cols-5" data-testid="visual-safety">
    {SAFE.map(([Icon, text]) => (
      <li key={text} className="flex flex-col gap-3 border-t border-[rgb(222,226,230)] pt-4 sm:border-l sm:border-t-0 sm:pl-4 sm:pt-0">
        <Icon className="h-5 w-5 text-[rgb(17,17,18)]" strokeWidth={1.5} /><span className="text-[14px] leading-snug text-[rgb(17,17,18)]">{text}</span>
      </li>
    ))}
  </ul>
);

export const ResultsKpis = ({ data }) => {
  const [ref, t] = useLoop(9000);
  const s = data?.stats;
  const real = s && s.calls > 0;
  const v = real ? [s.calls, s.booked, s.money.total] : [24, 9, 801];
  const k = Math.min(1, t / 1800);
  return (
    <div ref={ref} className="flex h-full flex-col" data-testid="visual-results">
      <div className="flex items-center justify-between"><Mono className="text-[rgb(99,109,122)]">Results</Mono>{!real && <Example />}</div>
      <div className="mt-auto grid grid-cols-3 gap-2">
        {[["Calls", Math.round(v[0] * k)], ["Booked", Math.round(v[1] * k)], ["Money", `$${Math.round(v[2] * k)}`]].map(([l, n]) => (
          <div key={l}><p className="text-[28px] font-medium tabular-nums leading-none tracking-[-0.03em] text-[rgb(17,17,18)]">{n}</p><p className="mt-1 text-[12px] text-[rgb(99,109,122)]">{l}</p></div>
        ))}
      </div>
    </div>
  );
};

export const Mistakes = ({ data }) => {
  const p = data?.practice;
  return (
    <div className="flex h-full flex-col" data-testid="visual-mistakes">
      <div className="flex items-center justify-between"><Mono className="text-[rgb(99,109,122)]">Practice so far</Mono>{!p && <Example />}</div>
      <div className="mt-auto space-y-3">
        <p className="flex items-baseline justify-between"><span className="text-[40px] font-medium leading-none tracking-[-0.04em] text-[rgb(17,17,18)]">{p ? p.mistakes : 36}</span><span className="text-[13px] text-[rgb(99,109,122)]">mistakes caught</span></p>
        <p className="flex items-baseline justify-between border-t border-[rgb(222,226,230)] pt-3"><span className="text-[40px] font-medium leading-none tracking-[-0.04em] text-[rgb(17,17,18)]">{p ? p.lessons_kept : 12}</span><span className="text-[13px] text-[rgb(99,109,122)]">lessons kept</span></p>
      </div>
    </div>
  );
};
