const STEPS = [
  ["Teach", "Ava reads your website and files, then calls you to fill in anything missing."],
  ["Practice", "She talks with pretend customers and must pass a driving test before any real call."],
  ["Go Live", "She calls customers who agreed to hear from you and books them into your open times."],
];

export const HowItWorks = () => (
  <section id="how" data-testid="how-it-works" className="section-y bg-white">
    <div className="container-x">
      <p className="eyebrow text-quiet">How it works</p>
      <h2 className="mt-3 max-w-2xl text-[30px] leading-tight text-ink md:text-[36px]">Three steps, and Ava only calls once she's ready.</h2>
      <ol className="mt-12 grid grid-cols-1 gap-0 md:grid-cols-12 md:gap-8">
        {STEPS.map(([title, body], i) => (
          <li key={title} data-testid={`how-step-${i + 1}`} className="relative border-l border-hairline pb-10 pl-6 last:pb-0 md:col-span-4 md:border-l-0 md:border-t md:pb-0 md:pl-0 md:pt-6">
            <span className="absolute -left-[3px] top-1 h-1.5 w-1.5 rounded-full bg-ink md:-top-[3px] md:left-0" />
            <p className="eyebrow text-quiet">{String(i + 1).padStart(2, "0")}</p>
            <h3 className="mt-2 text-xl text-ink">{title}</h3>
            <p className="mt-2 max-w-sm text-[15px] leading-relaxed text-body">{body}</p>
          </li>
        ))}
      </ol>
    </div>
  </section>
);
