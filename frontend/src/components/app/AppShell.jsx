import { useEffect, useState } from "react";
import { NavLink, useNavigate } from "react-router-dom";
import { IdCard, MessagesSquare, PhoneCall, BarChart3, Settings2, LogOut, Check, Lock } from "lucide-react";
import { api } from "../../lib/api";
import { useAuth } from "../../context/AuthContext";
import { Skeleton } from "../ui/skeleton";
import { useWelcome, WelcomeCard } from "../onboarding/Welcome";

const NAV = [["/card", "Card", IdCard], ["/practice", "Practice", MessagesSquare], ["/golive", "Go Live", PhoneCall], ["/results", "Results", BarChart3]];

const useProgress = () => {
  const [p, setP] = useState(null);
  useEffect(() => {
    Promise.all([api.get("/card").catch(() => null), api.get("/golive").catch(() => null)]).then(([c, g]) => {
      const teach = !!c?.data?.card?.confirmed_at;
      const practice = !!g && !g.data.locked;
      setP({ business: c?.data?.business?.business_name || "", steps: [["Teach", teach ? "done" : "current"], ["Practice", practice ? "done" : teach ? "current" : "locked"], ["Go Live", practice ? "current" : "locked"]] });
    });
  }, []);
  return p;
};

const Item = ({ to, label, icon: Icon }) => (
  <NavLink to={to} data-testid={`nav-${label.toLowerCase().replace(" ", "-")}`}
    className={({ isActive }) => `flex h-10 items-center justify-center gap-3 rounded-lg px-3 text-[15px] transition-colors lg:justify-start ${isActive ? "bg-fill text-ink" : "text-body hover:bg-soft hover:text-ink"}`}>
    <Icon className="h-[18px] w-[18px] shrink-0" /><span className="hidden lg:inline">{label}</span>
  </NavLink>
);

const Sidebar = ({ business, onLogout }) => (
  <aside data-testid="main-nav" className="fixed inset-y-0 left-0 z-40 hidden w-[72px] flex-col border-r border-hairline bg-white px-3 py-5 sm:flex lg:w-60">
    <div className="px-2 pb-6 lg:px-3">
      <a href="/" className="text-xl font-medium tracking-[-0.03em] text-ink" data-testid="brand-logo"><span className="lg:hidden">B</span><span className="hidden lg:inline">Booked</span></a>
      <p className="mt-1 hidden truncate text-sm text-body lg:block" data-testid="sidebar-business-name">{business}</p>
    </div>
    <nav className="flex flex-1 flex-col gap-1">{NAV.map(([to, label, icon]) => <Item key={to} to={to} label={label} icon={icon} />)}</nav>
    <div className="flex flex-col gap-1 border-t border-hairline pt-3">
      <Item to="/onboarding?edit=1" label="Settings" icon={Settings2} />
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

const Progress = ({ steps }) => (
  <ol data-testid="progress-bar" className="flex items-center gap-1.5 whitespace-nowrap text-[13px] sm:gap-2 sm:text-sm">
    {steps.map(([label, state], i) => (
      <li key={label} className="flex items-center gap-1.5 sm:gap-2" data-testid={`progress-${label.toLowerCase().replace(" ", "-")}`} data-state={state}>
        {i > 0 && <span className="h-px w-3 bg-hairline sm:w-10" />}
        <span className={`grid h-5 w-5 place-items-center rounded-full text-[11px] ${state === "done" ? "bg-ink text-white" : state === "current" ? "border border-ink text-ink" : "border border-hairline text-quiet"}`}>
          {state === "done" ? <Check className="h-3 w-3" /> : state === "locked" ? <Lock className="h-2.5 w-2.5" /> : i + 1}
        </span>
        <span className={state === "locked" ? "text-quiet" : "text-ink"}>{label}</span>
      </li>
    ))}
  </ol>
);

export const AppShell = ({ testId, children }) => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const p = useProgress();
  const w = useWelcome();
  return (
    <div data-testid={testId} className="min-h-screen bg-white">
      <Sidebar business={p?.business} onLogout={async () => { await logout(); navigate("/", { replace: true }); }} />
      <BottomBar />
      <div className="pb-20 sm:pb-0 sm:pl-[72px] lg:pl-60">
        <div className="border-b border-hairline">
          <div className="mx-auto flex h-14 max-w-container items-center justify-between gap-4 px-4 sm:px-6 lg:px-8">
            {p ? <Progress steps={p.steps} /> : <Skeleton className="h-5 w-64" />}
            {user?.is_demo && !w.open && <button type="button" onClick={w.reopen} data-testid="welcome-reopen-link" className="text-sm text-body hover:text-ink">Welcome</button>}
          </div>
        </div>
        {user?.is_demo && w.open && <WelcomeCard onClose={w.close} />}
        <main className="mx-auto max-w-container space-y-6 px-4 pb-16 pt-8 sm:px-6 lg:px-8">{children}</main>
      </div>
    </div>
  );
};

export const PageHeader = ({ title, sub, testId, children }) => (
  <div className="flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
    <div className="min-w-0">
      <h1 data-testid={testId} className="break-words text-[28px] font-medium leading-tight tracking-[-0.02em] text-ink md:text-[32px]">{title}</h1>
      {sub && <p className="mt-1 max-w-2xl text-[15px] text-body">{sub}</p>}
    </div>
    {children && <div className="flex shrink-0 flex-wrap items-start gap-3">{children}</div>}
  </div>
);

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
    <Skeleton className="h-9 w-64" />
    <Skeleton className="h-4 w-96 max-w-full" />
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
