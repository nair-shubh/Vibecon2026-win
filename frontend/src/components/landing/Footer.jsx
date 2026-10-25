import { Logo } from "../Logo";
import { BUILD_ID } from "../../buildId";
import { JudgeLogin } from "../onboarding/JudgeLogin";
import { Reveal } from "./Reveal";

export const FinalCta = ({ onStart, signedIn }) => (
  <section data-testid="final-cta" className="relative overflow-hidden bg-black py-28 text-white md:py-36">
    <div aria-hidden className="lp-glow pointer-events-none absolute inset-0 opacity-40 blur-3xl"
      style={{ background: "radial-gradient(35% 60% at 35% 50%, rgba(241,184,140,0.28), transparent 70%), radial-gradient(35% 60% at 65% 50%, rgba(122,164,184,0.3), transparent 70%)" }} />
    <Reveal className="relative mx-auto flex w-full max-w-[1200px] flex-col items-center px-5 text-center sm:px-6">
      <span className="font-mono text-[12px] uppercase tracking-[0.08em] text-white/50">Live demo</span>
      <h2 className="mt-4 text-[36px] font-medium leading-[1.05] tracking-[-0.03em] md:text-[56px]">See Ava book a job</h2>
      <div className="mt-9">
        {signedIn ? <button type="button" onClick={onStart} data-testid="final-cta-button" className="inline-flex h-12 items-center rounded-md bg-white px-6 text-[15px] font-medium text-[rgb(17,17,18)] hover:bg-[rgb(230,232,235)]">Open app</button>
          : <JudgeLogin trigger={<button type="button" data-testid="final-cta-button" className="inline-flex h-12 items-center rounded-md bg-white px-6 text-[15px] font-medium text-[rgb(17,17,18)] transition-colors hover:bg-[rgb(230,232,235)]">Try the live demo</button>} />}
      </div>
    </Reveal>
  </section>
);

const Col = ({ title, links }) => (
  <div>
    <p className="font-mono text-[11px] uppercase tracking-[0.08em] text-[rgb(168,168,174)]">{title}</p>
    <ul className="mt-4 space-y-2.5">{links.map(([href, label, id]) => <li key={href}><a href={href} data-testid={id} className="text-[14px] text-[rgb(80,87,97)] transition-colors hover:text-[rgb(17,17,18)]">{label}</a></li>)}</ul>
  </div>
);

export const Footer = () => (
  <footer data-testid="footer" className="bg-white pb-10 pt-16">
    <div className="mx-auto w-full max-w-[1200px] px-5 sm:px-6">
      <div className="flex flex-col justify-between gap-10 sm:flex-row">
        <div><Logo /><p className="mt-3 text-[13px] text-[rgb(168,168,174)]">Made for VibeCon SF 2026</p></div>
        <div className="flex gap-16">
          <Col title="Product" links={[["#how", "How it works", "footer-how-link"], ["#pricing", "Pricing", "footer-pricing-link"]]} />
          <Col title="Legal" links={[["/terms", "Terms", "footer-terms-link"], ["/privacy", "Privacy", "footer-privacy-link"]]} />
        </div>
      </div>
      <div className="mt-14 flex flex-col justify-between gap-2 border-t border-[rgb(232,235,237)] pt-6 text-[12px] text-[rgb(168,168,174)] sm:flex-row">
        <span>© 2026 Booked</span>
        <span className="font-mono" data-testid="build-id">{BUILD_ID}</span>
      </div>
    </div>
  </footer>
);
