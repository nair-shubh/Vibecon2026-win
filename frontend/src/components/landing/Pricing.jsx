import { Check } from "lucide-react";
import { Reveal } from "./Reveal";

const INCLUDED = ["Studies your website and files", "Teaching calls", "Practice and a driving test", "Calls in local hours", "Bookings into your open times", "Optional Stripe payment links"];

export const Pricing = ({ onStart }) => (
  <section id="pricing" data-testid="pricing" className="scroll-mt-24 bg-[rgb(248,248,248)] py-24 md:py-32">
    <Reveal className="mx-auto flex w-full max-w-[760px] flex-col items-center px-5 text-center sm:px-6" data-testid="plan-card">
      <span className="font-mono text-[12px] uppercase tracking-[0.08em] text-[rgb(99,109,122)]">Pricing</span>
      <p className="mt-6 flex items-baseline gap-2 text-[rgb(17,17,18)]"><span className="text-[96px] font-medium leading-none tracking-[-0.05em] md:text-[128px]" data-testid="plan-price">$30</span><span className="text-[18px] text-[rgb(80,87,97)]">/month</span></p>
      <p className="mt-4 text-[17px] text-[rgb(80,87,97)]">One plan. Everything included. Cancel any time.</p>
      <ul className="mt-10 flex flex-wrap justify-center gap-x-6 gap-y-3">
        {INCLUDED.map((t) => <li key={t} className="flex items-center gap-2 text-[14px] text-[rgb(17,17,18)]"><Check className="h-4 w-4 text-[rgb(122,164,184)]" />{t}</li>)}
      </ul>
      <button type="button" onClick={onStart} data-testid="pricing-cta-button" className="mt-12 inline-flex h-12 items-center rounded-md bg-[rgb(17,17,18)] px-8 text-[15px] font-medium text-white transition-colors hover:bg-[rgb(42,42,44)]">Get started</button>
      <p className="mt-4 text-[13px] text-[rgb(99,109,122)]" data-testid="founding-offer">Founding member: a one-time $19 for early supporters.</p>
    </Reveal>
  </section>
);
