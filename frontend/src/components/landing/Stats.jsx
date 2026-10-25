import { Reveal } from "./Reveal";

const STATS = [
  ["37%", "of estimates close on the first visit.", "ServiceTitan"],
  ["78%", "of people give up after an unanswered call.", "CallRail"],
  ["23%", "of companies never respond to leads.", "Harvard Business Review, 2011"],
];

export const Stats = () => (
  <section id="impact" data-testid="stats" className="scroll-mt-24 bg-white py-24 md:py-32">
    <div className="mx-auto w-full max-w-[1200px] px-5 sm:px-6">
      <span className="font-mono text-[12px] uppercase tracking-[0.08em] text-[rgb(99,109,122)]">Why it matters</span>
      <div className="mt-10 grid grid-cols-1 border-y border-[rgb(222,226,230)] md:grid-cols-3">
        {STATS.map(([n, text, src], i) => (
          <Reveal key={src} className={`py-10 md:px-10 md:py-14 ${i ? "border-t border-[rgb(222,226,230)] md:border-l md:border-t-0" : "md:pl-0"}`} data-testid={`stat-${i + 1}`}>
            <p className="text-[80px] font-medium leading-[0.9] tracking-[-0.05em] text-[rgb(17,17,18)] lg:text-[112px]">{n}</p>
            <p className="mt-6 max-w-[280px] text-[16px] leading-relaxed text-[rgb(80,87,97)]">{text}</p>
            <p className="mt-4 font-mono text-[11px] uppercase tracking-[0.08em] text-[rgb(168,168,174)]">{src}</p>
          </Reveal>
        ))}
      </div>
    </div>
  </section>
);
