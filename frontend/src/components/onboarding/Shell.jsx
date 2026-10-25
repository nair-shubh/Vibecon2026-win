import { Check, Loader2, CloudOff } from "lucide-react";
import { Button } from "../ui/button";
import { Logo } from "../Logo";
import { useAuth } from "../../context/AuthContext";
import { useWelcome, WelcomeCard } from "./Welcome";

export const StepCard = ({ testId, eyebrow, title, subtitle, children, footer }) => (
  <section data-testid={testId} className="rise rounded-panel border border-hairline bg-white">
    <div className="p-5 sm:p-8">
      {eyebrow && <p className="text-xs font-semibold uppercase tracking-wider text-ink">{eyebrow}</p>}
      <h1 className="mt-1 font-display text-2xl font-medium tracking-tight text-ink sm:text-3xl">{title}</h1>
      {subtitle && <p className="mt-2 text-sm leading-relaxed text-body sm:text-base">{subtitle}</p>}
      <div className="mt-6 sm:mt-8">{children}</div>
    </div>
    {footer && (
      <div className="flex flex-col-reverse gap-3 border-t border-hairline bg-soft px-5 py-4 sm:flex-row sm:items-center sm:justify-between sm:px-8">
        {footer}
      </div>
    )}
  </section>
);

export const PrimaryButton = ({ children, loading, className = "", ...props }) => (
  <Button {...props} disabled={loading || props.disabled}
    className={`lift h-11 w-full rounded-lg bg-ink px-6 font-semibold text-white hover:bg-[#2a2a2c] sm:w-auto ${className}`}>
    {loading && <Loader2 className="mr-2 h-4 w-4 animate-spin" />}
    {children}
  </Button>
);

export const GhostButton = ({ children, className = "", ...props }) => (
  <Button variant="ghost" {...props} className={`h-11 w-full rounded-full font-semibold text-body sm:w-auto ${className}`}>
    {children}
  </Button>
);

const SaveIndicator = ({ state }) => {
  if (state === "saving")
    return <span data-testid="save-indicator" className="flex items-center gap-1.5 text-xs text-body"><Loader2 className="h-3.5 w-3.5 animate-spin" />Saving</span>;
  if (state === "error")
    return <span data-testid="save-indicator" className="flex items-center gap-1.5 text-xs text-red-600"><CloudOff className="h-3.5 w-3.5" />Not saved</span>;
  if (state === "saved")
    return <span data-testid="save-indicator" className="flex items-center gap-1.5 text-xs text-emerald-700"><Check className="h-3.5 w-3.5" />Saved</span>;
  return <span data-testid="save-indicator" className="text-xs text-quiet">Progress saves automatically</span>;
};

const NAV = [["/card", "Card"], ["/practice", "Practice"], ["/golive", "Go Live"], ["/results", "Results"]];

export const AppHeader = (props) => {
  const { user } = useAuth();
  const w = useWelcome();
  const demo = props.nav && user?.is_demo;
  return (
    <>
      <Header {...props} onWelcome={demo && !w.open ? w.reopen : null} />
      {demo && w.open && <WelcomeCard onClose={w.close} />}
    </>
  );
};

const Header = ({ email, saveState, onLogout, nav, onWelcome }) => (
  <header className="sticky top-0 z-50 border-b border-hairline bg-white/85 backdrop-blur-md">
    <div className="mx-auto flex max-w-5xl items-center justify-between gap-3 px-4 py-3 md:px-8">
      <div className="flex min-w-0 items-center gap-4 md:gap-6">
        <Logo />
        {nav && (
          <nav className="flex gap-1 overflow-x-auto" data-testid="main-nav">
            {NAV.map(([to, label]) => (
              <a key={to} href={to} data-testid={`nav-${label.toLowerCase().replace(" ", "-")}`}
                className={`whitespace-nowrap rounded-full px-3 py-1.5 text-sm font-medium transition-colors ${window.location.pathname === to ? "bg-ink text-white" : "text-body hover:bg-soft"}`}>{label}</a>
            ))}
          </nav>
        )}
      </div>
      <div className="flex items-center gap-3 md:gap-5">
        {onWelcome && <button type="button" onClick={onWelcome} data-testid="welcome-reopen-link" className="text-sm font-medium text-ink hover:underline">Welcome</button>}
        {saveState && <SaveIndicator state={saveState} />}
        <span data-testid="header-user-email" className="hidden text-sm text-body md:inline">{email}</span>
        <Button data-testid="logout-button" variant="outline" size="sm" onClick={onLogout} className="rounded-full border-hairline font-semibold">
          Sign out
        </Button>
      </div>
    </div>
  </header>
);
