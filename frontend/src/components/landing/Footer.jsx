import { Logo } from "../Logo";
import { BUILD_ID } from "../../buildId";

export const FinalCta = ({ onStart }) => (
  <section data-testid="final-cta" className="section-y bg-black text-white">
    <div className="container-x flex flex-col items-start justify-between gap-8 md:flex-row md:items-end">
      <div>
        <p className="eyebrow text-quiet">Get started</p>
        <h2 className="mt-3 max-w-xl text-[30px] leading-tight md:text-[36px]">Let Ava learn your business today.</h2>
      </div>
      <button type="button" onClick={onStart} data-testid="final-cta-button" className="btn btn-lg btn-primary-dark w-full md:w-auto">Get started</button>
    </div>
  </section>
);

export const Footer = () => (
  <footer data-testid="footer" className="border-t border-hairline bg-white py-10">
    <div className="container-x flex flex-col gap-6 sm:flex-row sm:items-center sm:justify-between">
      <div className="flex items-center gap-4">
        <Logo />
        <span className="text-sm text-quiet">Made for VibeCon SF 2026</span>
      </div>
      <div className="flex items-center gap-6 text-sm text-body">
        <a href="/terms" data-testid="footer-terms-link" className="hover:text-ink">Terms</a>
        <a href="/privacy" data-testid="footer-privacy-link" className="hover:text-ink">Privacy</a>
        <span className="font-mono text-[11px] text-quiet" data-testid="build-id">{BUILD_ID}</span>
      </div>
    </div>
  </footer>
);
