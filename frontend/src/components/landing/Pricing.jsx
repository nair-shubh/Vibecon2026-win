import { Check } from "lucide-react";

const INCLUDED = [
  "Ava studies your website and files and builds your business card",
  "Short teaching calls to fill in anything missing",
  "Practice rounds and a driving test before any real call",
  "Calls to customers who agreed to be contacted, within local calling hours",
  "Bookings into your open times, with optional Stripe payment links",
  "Learns from real calls, with every lesson approved by you",
];

export const Pricing = ({ onStart }) => (
  <section id="pricing" data-testid="pricing" className="section-y bg-white">
    <div className="container-x grid grid-cols-1 gap-10 md:grid-cols-12 md:gap-8">
      <div className="md:col-span-5">
        <p className="eyebrow text-quiet">Pricing</p>
        <h2 className="mt-3 text-[30px] leading-tight text-ink md:text-[36px]">One plan. Everything included.</h2>
        <p className="mt-4 max-w-md text-[15px] leading-relaxed text-body">Setup is free. Pick your plan at the end of setup and cancel any time.</p>
      </div>
      <div className="rounded-panel border border-hairline p-6 sm:p-8 md:col-span-7" data-testid="plan-card">
        <p className="eyebrow text-quiet">Booked</p>
        <p className="mt-3 flex items-baseline gap-1 text-ink">
          <span className="text-5xl font-normal tracking-[-0.03em]" data-testid="plan-price">$30</span>
          <span className="text-body">/month</span>
        </p>
        <ul className="mt-6 space-y-3">
          {INCLUDED.map((t) => (
            <li key={t} className="flex gap-3 text-[15px] text-body"><Check className="mt-1 h-4 w-4 shrink-0 text-ink" />{t}</li>
          ))}
        </ul>
        <button type="button" onClick={onStart} data-testid="pricing-cta-button" className="btn btn-primary mt-8 w-full sm:w-auto">Get started</button>
        <p className="mt-4 text-sm text-body" data-testid="founding-offer">Founding member: a one-time $19 for early supporters.</p>
      </div>
    </div>
  </section>
);
