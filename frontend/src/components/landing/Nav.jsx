import { useState } from "react";
import { Menu, X } from "lucide-react";
import { Logo } from "../Logo";

const LINKS = [["#how", "How it works", "nav-how-link"], ["#impact", "Why it matters", "nav-impact-link"], ["#pricing", "Pricing", "nav-pricing-link"]];

export const LandingNav = ({ onStart, onSignIn, signedIn }) => {
  const [open, setOpen] = useState(false);
  return (
    <div className="fixed inset-x-0 top-0 z-50 pt-3 sm:pt-4">
      <div className="mx-auto w-full max-w-[1200px] px-3 sm:px-6">
        <nav data-testid="landing-nav" className="rounded-lg border border-white/10 bg-[rgb(17,17,18)]/85 backdrop-blur-md">
          <div className="flex h-14 items-center justify-between pl-4 pr-2 sm:pl-5">
            <div className="flex items-center gap-10">
              <Logo dark />
              <div className="hidden items-center gap-7 md:flex">
                {LINKS.map(([href, label, id]) => <a key={href} href={href} data-testid={id} className="text-sm text-white/65 transition-colors duration-200 hover:text-white">{label}</a>)}
              </div>
            </div>
            <div className="flex items-center gap-1 sm:gap-3">
              <button type="button" onClick={onSignIn} data-testid="header-login-button" className="hidden px-2 text-sm text-white/75 transition-colors hover:text-white sm:block">{signedIn ? "Open app" : "Sign in"}</button>
              <button type="button" onClick={onStart} data-testid="nav-get-started-button" className="inline-flex h-10 items-center rounded-md bg-white px-4 text-sm font-medium text-[rgb(17,17,18)] transition-colors hover:bg-[rgb(230,232,235)]">Get started</button>
              <button type="button" onClick={() => setOpen((o) => !o)} aria-label="Menu" data-testid="nav-menu-button" className="grid h-10 w-10 place-items-center text-white/80 md:hidden">
                {open ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
              </button>
            </div>
          </div>
          {open && (
            <div className="border-t border-white/10 px-4 py-3 md:hidden" data-testid="nav-mobile-menu">
              {LINKS.map(([href, label]) => <a key={href} href={href} onClick={() => setOpen(false)} className="block py-2.5 text-[15px] text-white/80">{label}</a>)}
              <button type="button" onClick={onSignIn} className="block py-2.5 text-[15px] text-white/80">{signedIn ? "Open app" : "Sign in"}</button>
            </div>
          )}
        </nav>
      </div>
    </div>
  );
};
