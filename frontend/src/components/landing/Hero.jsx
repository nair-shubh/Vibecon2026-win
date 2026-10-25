import { JudgeLogin } from "../onboarding/JudgeLogin";

export const Hero = ({ onStart, signedIn }) => (
  <section data-testid="hero" className="relative overflow-hidden bg-black pb-40 pt-36 text-white md:pb-56 md:pt-44">
    <div aria-hidden className="dot-grid pointer-events-none absolute inset-y-0 right-0 w-1/2 [mask-image:linear-gradient(to_left,black,transparent)]" />
    <div className="container-x relative flex flex-col items-center text-center">
      <span className="eyebrow rounded-full border border-white/15 px-3 py-1 text-white/70" data-testid="hero-eyebrow">
        AI salesperson for small business
      </span>
      <h1 className="mt-8 max-w-4xl text-[34px] font-normal leading-[1.08] tracking-[-0.03em] sm:text-[56px] lg:text-[64px]" data-testid="hero-title">
        Your customers call.<br />Ava books the job.
      </h1>
      <p className="mt-6 max-w-xl text-base leading-relaxed text-quiet md:text-lg">
        She learns your business, practices until she passes a driving test, then calls the customers who asked to hear from you.
      </p>
      <div className="mt-10 flex w-full flex-col items-center justify-center gap-3 sm:w-auto sm:flex-row">
        <button type="button" onClick={onStart} data-testid="get-started-button" className="btn btn-lg btn-primary-dark w-full sm:w-auto">
          {signedIn ? "Continue setup" : "Get started"}
        </button>
        {!signedIn && (
          <JudgeLogin trigger={<button type="button" data-testid="hero-demo-button" className="btn btn-lg btn-dark-secondary w-full sm:w-auto">Try the live demo</button>} />
        )}
      </div>
    </div>
  </section>
);
