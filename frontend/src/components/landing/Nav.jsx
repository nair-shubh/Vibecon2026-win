import { Logo } from "../Logo";

export const LandingNav = ({ onStart, onSignIn, signedIn }) => (
  <div className="absolute inset-x-0 top-0 z-50 pt-4">
    <div className="container-x">
      <nav data-testid="landing-nav" className="flex h-14 items-center justify-between rounded-panel border border-white/10 bg-night/70 pl-5 pr-2 backdrop-blur-md">
        <div className="flex items-center gap-8">
          <Logo dark />
          <div className="hidden items-center gap-6 sm:flex">
            <a href="#how" data-testid="nav-how-link" className="text-sm text-white/70 transition-colors hover:text-white">How it works</a>
            <a href="#pricing" data-testid="nav-pricing-link" className="text-sm text-white/70 transition-colors hover:text-white">Pricing</a>
          </div>
        </div>
        <div className="flex items-center gap-2 sm:gap-4">
          <button type="button" onClick={onSignIn} data-testid="header-login-button" className="px-2 text-sm text-white/80 transition-colors hover:text-white">
            {signedIn ? "Open app" : "Sign in"}
          </button>
          <button type="button" onClick={onStart} data-testid="nav-get-started-button" className="btn btn-primary-dark h-10 px-4 text-sm">Get started</button>
        </div>
      </nav>
    </div>
  </div>
);
