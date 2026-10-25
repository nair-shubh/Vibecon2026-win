import { useState } from "react";
import { NavLink, useLocation, useNavigate } from "react-router-dom";
import { IdCard, MessagesSquare, PhoneCall, BarChart3, Settings2, LogOut, Check, Lock } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { Skeleton } from "../ui/skeleton";
import { useWelcome, WelcomeCard } from "../onboarding/Welcome";
import { useNextStep, stepsFor, NextButton } from "./nextStep";
import { BUILD_ID } from "../../buildId";
import { Mark } from "../Logo";

const NAV = [["/card", "Card", IdCard], ["/practice", "Practice", MessagesSquare], ["/golive", "Go Live", PhoneCall], ["/results", "Results", BarChart3]];
const STEP_TO = { Teach: "/card", Practice: "/practice", "Go Live": "/golive" };
const LOCKED_WHY = { Practice: "Confirm your card first", "Go Live": "Pass the driving test first" };

const Item = ({ to, label, icon: Icon, still }) => still !== undefined ? (
  <span className={`flex h-10 items-center gap-3 rounded-lg px-3 text-[15px] ${still ? "bg-fill text-ink" : "text-body"}`}><Icon className="h-[18px] w-[18px] shrink-0" />{label}</span>
) : (
  <NavLink to={to} data-testid={`nav-${label.toLowerCase().replace(" ", "-")}`}
    className={({ isActive }) => `flex h-10 items-center justify-center gap-3 rounded-lg px-3 text-[15px] transition-colors lg:justify-start ${isActive ? "bg-fill text-ink" : "text-body hover:bg-soft hover:text-ink"}`}>
    <Icon className="h-[18px] w-[18px] shrink-0" /><span className="hidden lg:inline">{label}</span>
  </NavLink>
);

export const Sidebar = ({ business, onLogout, embed = false, active }) => (
  <aside data-testid={embed ? undefined : "main-nav"} className={`${embed ? "relative flex w-60 shrink-0" : "fixed inset-y-0 left-0 z-40 hidden w-[72px] sm:flex lg:w-60"} flex-col border-r border-hairline bg-white px-3 py-5`}>
    <div className="px-2 pb-6 lg:px-3">
      <a href="/" className="inline-flex items-center gap-2 text-xl font-medium tracking-[-0.03em] text-ink" data-testid="brand-logo"><Mark className="h-6 w-6" /><span className="hidden lg:inline">Booked</span></a>
      <p className="mt-1 hidden truncate text-sm text-body lg:block" data-testid="sidebar-business-name">{business}</p>
    </div>
    <nav className="flex flex-1 flex-col gap-1">{NAV.map(([to, label, icon]) => <Item key={to} to={to} label={label} icon={icon} still={embed ? label === active : undefined} />)}</nav>
    <div className="flex flex-col gap-1 border-t border-hairline pt-3">
      <Item to="/onboarding?edit=1" label="Settings" icon={Settings2} still={embed ? false : undefined} />
      <button type="button" onClick={onLogout} data-testid="logout-button" className="flex h-10 items-center justify-center gap-3 rounded-lg px-3 text-[15px] text-body hover:bg-soft hover:text-ink lg:justify-start">
        <LogOut className="h-[18px] w-[18px]" /><span className="hidden lg:inline">Sign out</span>
      </button>
    </div>
  </aside>
);

const BottomBar = () => (
  <nav data-testid="bottom-nav" className="fixed inset-x-0 bottom-0 z-40 grid grid-cols-5 border-t border-hairline bg-white sm:hidden">
    {[...NAV, ["/onboarding?edit=1", "Settings", Settings2]].map(([to, label, Icon]) => (
      <NavLink key={to} to={to} data-testid={`bottom-nav-${label.toLowerCase().replace(" ", "-")}`}
        className={({ isActive }) => `flex h-14 flex-col items-center justify-center gap-0.5 text-[11px] ${isActive ? "text-ink" : "text-quiet"}`}>
        <Icon className="h-5 w-5" />{label}
      </NavLink>
    ))}
  </nav>
);

export const Stepper = ({ steps }) => {
  const navigate = useNavigate();
  return (
    <ol data-testid="progress-bar" className="grid grid-cols-3 gap-2">
      {steps.map(([label, state], i) => {
        const locked = state === "locked";
        return (
          <li key={label}>
            <button type="button" disabled={locked} title={locked ? LOCKED_WHY[label] : undefined} onClick={() => navigate(STEP_TO[label])}
              data-testid={`progress-${label.toLowerCase().replace(" ", "-")}`} data-state={state}
              className={`flex h-12 w-full items-center gap-2 rounded-lg border px-3 text-base transition-colors sm:gap-3 sm:px-4 ${state === "current" ? "border-ink text-ink" : state === "done" ? "border-hairline text-ink hover:bg-soft" : "cursor-not-allowed border-hairline text-quiet"}`}>
              <span className={`grid h-6 w-6 shrink-0 place-items-center rounded-full text-sm ${state === "done" ? "bg-ink text-white" : state === "current" ? "bg-ink text-white" : "border border-hairline"}`}>
                {state === "done" ? <Check className="h-3.5 w-3.5" /> : locked ? <Lock className="h-3 w-3" /> : i + 1}
              </span>
              <span className="truncate">{label}</span>
            </button>
          </li>
        );
      })}
    </ol>
  );
};

const SENTENCE = {
  card: (a) => `Next: Teach. Check your card and answer what's open so ${a} knows your business.`,
  practice: (a) => `Next: Practice. ${a} will chat with pretend customers built from your card.`,
  test: () => "Next: Driving test. Pass it to unlock real calls.",
  start: () => "Next: Go Live. Add people who agreed to hear from you, then start calling.",
  results: (a) => `${a} is calling. See how real calls are going.`,
};

const NextBanner = ({ state, step }) => {
  const { pathname } = useLocation();
  if (!step) return null;
  const here = pathname.startsWith(step.to);
  return (
    <div data-testid="next-step-banner" className="flex flex-col gap-3 rounded-lg bg-soft px-4 py-3 sm:flex-row sm:items-center sm:justify-between">
      <p className="text-[15px] text-ink">{SENTENCE[step.key](state.assistant || "Ava")}</p>
      {!here && <NextButton step={step} testId="next-step-banner-button" large={false} />}
    </div>
  );
};

export const AppShell = ({ testId, children }) => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const { state, step } = useNextStep();
  const w = useWelcome();
  return (
    <div data-testid={testId} className="min-h-screen bg-white">
      <Sidebar business={state?.business} onLogout={async () => { await logout(); navigate("/", { replace: true }); }} />
      <BottomBar />
      <div className="pb-20 sm:pb-0 sm:pl-[72px] lg:pl-60">
        {user?.is_demo && w.open && <WelcomeCard onClose={w.close} />}
        <div className="mx-auto max-w-container space-y-3 px-4 pt-6 sm:px-6 lg:px-8">
          {state ? <Stepper steps={stepsFor(state)} /> : <Skeleton className="h-12 w-full" />}
          {state && <NextBanner state={state} step={step} />}
          {user?.is_demo && !w.open && <button type="button" onClick={w.reopen} data-testid="welcome-reopen-link" className="text-sm text-body hover:text-ink">Welcome</button>}
        </div>
        <main className="mx-auto max-w-container space-y-6 px-4 pb-16 pt-8 sm:px-6 lg:px-8">{children}</main>
        <footer className="mx-auto max-w-container px-4 pb-6 sm:px-6 lg:px-8"><span className="font-mono text-[11px] text-quiet" data-testid="app-build-id">{BUILD_ID}</span></footer>
      </div>
    </div>
  );
};

export const Hero = ({ title, text, testId, children, aside }) => (
  <section data-testid="page-hero" className="rounded-panel border border-hairline bg-white p-6 sm:p-8">
    <div className="flex flex-col gap-6 lg:flex-row lg:items-end lg:justify-between">
      <div className="min-w-0">
        <h1 data-testid={testId} className="break-words text-[32px] font-medium leading-tight tracking-[-0.02em] text-ink sm:text-[40px]">{title}</h1>
        {text && <p className="mt-2 max-w-2xl text-xl text-body sm:text-[22px]" data-testid="hero-text">{text}</p>}
      </div>
      {children && <div className="flex shrink-0 flex-col gap-3 sm:flex-row sm:items-start">{children}</div>}
    </div>
    {aside}
  </section>
);

export const PageHeader = ({ title, sub, testId, children }) => <Hero title={title} text={sub} testId={testId}>{children}</Hero>;

export const Panel = ({ title, aside, testId, className = "", children }) => (
  <section data-testid={testId} className={`rounded-panel border border-hairline bg-white p-5 sm:p-6 ${className}`}>
    {(title || aside) && (
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        {title && <h2 className="text-lg font-medium tracking-[-0.01em] text-ink">{title}</h2>}
        {aside}
      </div>
    )}
    {children}
  </section>
);

export const PageSkeleton = ({ testId }) => (
  <AppShell testId={testId}>
    <Skeleton className="h-40 w-full" />
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
      <Skeleton className="h-80 lg:col-span-8" />
      <Skeleton className="h-80 lg:col-span-4" />
    </div>
  </AppShell>
);

export const Details = ({ label = "Show details", testId, children }) => {
  const [open, setOpen] = useState(false);
  return (
    <div>
      <button type="button" onClick={() => setOpen((o) => !o)} data-testid={testId} className="text-sm text-body underline-offset-4 hover:text-ink hover:underline">
        {open ? "Hide details" : label}
      </button>
      {open && <div className="mt-3">{children}</div>}
    </div>
  );
};

export const Fold = ({ title, count, testId, children, defaultOpen = false }) => (
  <details data-testid={testId} open={defaultOpen} className="group rounded-panel border border-hairline bg-white">
    <summary className="flex cursor-pointer list-none items-center justify-between gap-3 px-5 py-4 text-lg font-medium tracking-[-0.01em] text-ink">
      <span>{title}</span>
      <span className="flex items-center gap-3 text-sm font-normal text-body">{count !== undefined && <span className="eyebrow text-quiet">{count}</span>}<span className="transition-transform group-open:rotate-180">⌄</span></span>
    </summary>
    <div className="border-t border-hairline p-5">{children}</div>
  </details>
);
