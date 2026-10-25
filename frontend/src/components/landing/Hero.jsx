import { ArrowRight } from "lucide-react";
import { JudgeLogin } from "../onboarding/JudgeLogin";
import { RotatingName } from "./RotatingName";

export const Hero = ({ onStart, signedIn }) => (
  <section data-testid="hero" className="relative bg-black pb-16 pt-32 text-white sm:pt-40 md:pb-20 lg:pt-44">
    <div className="mx-auto flex w-full max-w-[1200px] flex-col items-center px-5 text-center sm:px-6">
      {!signedIn && (
        <JudgeLogin trigger={
          <button type="button" data-testid="announcement-pill" className="inline-flex h-8 items-center gap-2 rounded-md border border-white/12 bg-white/[0.04] px-3 text-[13px] text-white/70 transition-colors hover:text-white">
            <span className="font-mono text-[11px] uppercase tracking-[0.08em] text-white/50">VibeCon 2026</span>
            <span className="h-3 w-px bg-white/15" />
            Try the live demo <ArrowRight className="h-3.5 w-3.5" />
          </button>
        } />
      )}
      <h1 className="mt-7 text-[40px] font-medium leading-[1.08] tracking-[-0.03em] sm:text-[60px] lg:text-[72px]" data-testid="hero-title" aria-label="Ava answers your calls and books the job. And gets better with every call.">
        <span className="block text-white" aria-hidden><RotatingName /> answers your calls and books the job.</span>
        <span className="block text-[rgb(168,168,174)]" aria-hidden>And gets better with every call.</span>
      </h1>
      <p className="mt-6 max-w-[600px] text-base leading-relaxed text-[rgb(168,168,174)] md:text-lg" data-testid="hero-subtitle">
        Your AI receptionist and salesperson. Name her anything. She learns your business, practises in a safe simulator, then picks up, calls back and books.
      </p>
      <div className="mt-9 flex flex-col items-center gap-5 sm:flex-row sm:gap-7">
        <button type="button" onClick={onStart} data-testid="get-started-button" className="inline-flex h-12 items-center rounded-md bg-white px-6 text-[15px] font-medium text-[rgb(17,17,18)] transition-colors hover:bg-[rgb(230,232,235)]">
          {signedIn ? "Continue setup" : "Get started"}
        </button>
        {!signedIn && <JudgeLogin trigger={<button type="button" data-testid="hero-demo-button" className="inline-flex items-center gap-1.5 text-[15px] text-white/70 transition-colors hover:text-white">Try the live demo <ArrowRight className="h-4 w-4" /></button>} />}
      </div>
    </div>
  </section>
);
