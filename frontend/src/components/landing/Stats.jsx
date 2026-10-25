const STATS = [
  ["37%", "of estimates close on the first visit.", "ServiceTitan"],
  ["78%", "of people give up after an unanswered call.", "CallRail"],
  ["23%", "of companies never respond to leads.", "Harvard Business Review (2011)"],
];

export const Stats = () => (
  <section data-testid="stats" className="section-y bg-soft">
    <div className="container-x">
      <p className="eyebrow text-quiet">Why it matters</p>
      <h2 className="mt-3 max-w-2xl text-[30px] leading-tight text-ink md:text-[36px]">Most jobs are lost after the first conversation.</h2>
      <div className="mt-12 grid grid-cols-1 gap-10 md:grid-cols-12 md:gap-8">
        {STATS.map(([n, text, src], i) => (
          <div key={src} className="md:col-span-4" data-testid={`stat-${i + 1}`}>
            <p className="text-[56px] font-normal leading-none tracking-[-0.03em] text-ink">{n}</p>
            <p className="mt-4 max-w-xs text-[15px] leading-relaxed text-body">{i === 0 ? "Only " : ""}{n} {text}</p>
            <p className="eyebrow mt-4 text-quiet">Source: {src}</p>
          </div>
        ))}
      </div>
    </div>
  </section>
);
