import { useEffect, useState } from "react";
import { useInView, reducedMotion } from "./Reveal";

export const INK = "rgb(17,17,18)";
export const TAGS = {
  Website: "bg-[rgb(122,164,184)]/15 text-[rgb(62,104,124)]",
  File: "bg-[rgb(181,192,199)]/30 text-[rgb(80,87,97)]",
  "Call 1": "bg-[rgb(241,184,140)]/25 text-[rgb(150,84,36)]",
  You: "bg-[rgb(181,192,199)]/30 text-[rgb(80,87,97)]",
};

export const Mono = ({ children, className = "" }) => <span className={`font-mono text-[10px] uppercase tracking-[0.08em] ${className}`}>{children}</span>;
export const Example = ({ dark }) => <Mono className={`rounded border px-1.5 py-0.5 ${dark ? "border-white/15 text-white/50" : "border-[rgb(222,226,230)] text-[rgb(99,109,122)]"}`}>Example</Mono>;
export const fade = (on, x = false) => `transition-[opacity,transform] duration-500 ease-out ${on ? "opacity-100 translate-x-0 translate-y-0" : `opacity-0 ${x ? "-translate-x-6" : "translate-y-1"}`}`;

// Loop clock (ms) that only runs while in view; static end frame under reduced motion.
export const useLoop = (period, threshold = 0.3) => {
  const [ref, inView] = useInView(false, threshold);
  const still = reducedMotion();
  const [t, setT] = useState(still ? period : 0);
  useEffect(() => {
    if (still || !inView) return undefined;
    const id = setInterval(() => setT((x) => (x + 100) % period), 100);
    return () => clearInterval(id);
  }, [inView, still, period]);
  return [ref, still ? period : t];
};

export const Phone = ({ children, dark = false, className = "" }) => (
  <div className={`relative mx-auto w-[260px] rounded-[46px] bg-[rgb(17,17,18)] p-[10px] ring-1 ring-black/10 ${className}`}>
    <div className={`relative h-[520px] overflow-hidden rounded-[36px] ${dark ? "bg-[rgb(17,17,18)] text-white" : "bg-[rgb(248,248,248)] text-[rgb(17,17,18)]"}`}>
      <div className="absolute left-1/2 top-2.5 z-10 h-[26px] w-[88px] -translate-x-1/2 rounded-full bg-black" />
      <div className="flex justify-between px-7 pt-3.5 text-[11px] font-medium opacity-80"><span>9:41</span><span>5G</span></div>
      {children}
    </div>
  </div>
);

export const Dots = ({ dark }) => (
  <span className={`inline-flex gap-1 rounded-2xl px-3 py-2.5 ${dark ? "bg-white/10" : "bg-white"}`}>
    {[0, 1, 2].map((i) => <span key={i} className={`lp-dot h-1.5 w-1.5 rounded-full ${dark ? "bg-white/60" : "bg-[rgb(168,168,174)]"}`} style={{ animationDelay: `${i * 160}ms` }} />)}
  </span>
);

export const Bubble = ({ me, dark, children, on = true }) => (
  <p className={`max-w-[85%] rounded-2xl px-3 py-2 text-[12px] leading-snug ${fade(on)} ${me ? `self-end ${dark ? "bg-white text-[rgb(17,17,18)]" : "bg-[rgb(17,17,18)] text-white"}` : `self-start ${dark ? "bg-white/10 text-white" : "bg-white text-[rgb(17,17,18)]"}`}`}>{children}</p>
);
