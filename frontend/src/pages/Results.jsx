import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Loader2 } from "lucide-react";
import { toast } from "sonner";
import { api, errMsg } from "../lib/api";
import { useAuth } from "../context/AuthContext";
import { AppHeader } from "../components/onboarding/Shell";
import { RateChart } from "../components/results/RateChart";
import { Learned } from "../components/results/Learned";
import { RecentCalls } from "../components/results/RecentCalls";
import { OvernightCard } from "../components/results/Overnight";

const usd = (n) => `$${Number(n || 0).toLocaleString(undefined, { maximumFractionDigits: 2 })}`;

const Stat = ({ label, value, sub, testId }) => (
  <div className="rounded-3xl border border-slate-200/80 bg-white p-5">
    <p className="text-sm text-slate-500">{label}</p>
    <p className="mt-1 font-display text-4xl font-bold tracking-tight text-slate-900" data-testid={testId}>{value}</p>
    {sub && <p className="mt-1 text-xs text-slate-500">{sub}</p>}
  </div>
);

export default function Results() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [r, setR] = useState(null);
  const load = useCallback(() => api.get("/results").then(({ data }) => setR(data)).catch((e) => toast.error(errMsg(e))), []);
  useEffect(() => { load(); const t = setInterval(load, 10000); return () => clearInterval(t); }, [load]);
  if (!r) return <div data-testid="results-loading" className="flex min-h-screen items-center justify-center bg-page"><Loader2 className="h-6 w-6 animate-spin text-slate-400" /></div>;
  const s = r.stats;
  return (
    <div data-testid="results-page" className="min-h-screen bg-page">
      <AppHeader nav email={user?.email} onLogout={async () => { await logout(); navigate("/", { replace: true }); }} />
      <main className="mx-auto max-w-5xl space-y-6 px-4 pb-24 pt-6 md:px-8 md:pt-10">
        <h1 className="font-display text-4xl font-bold tracking-tight text-slate-900 sm:text-5xl" data-testid="results-title">Results</h1>
        <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
          <Stat label="Calls made" value={s.calls} sub={s.calls ? `${s.answered} answered` : "No real calls yet"} testId="stat-calls" />
          <Stat label="Booked" value={s.booked} testId="stat-booked" />
          <Stat label="Booking rate" value={s.booking_rate === null ? "–" : `${s.booking_rate}%`} sub={s.answered ? "of answered calls" : "No answered calls yet"} testId="stat-rate" />
          <Stat label="Money collected" value={usd(s.money.total)} sub={`${usd(s.money.today)} today`} testId="stat-money" />
          <Stat label="Minutes of calling" value={s.minutes} sub={`done for you by ${r.assistant_name}`} testId="stat-minutes" />
        </div>
        <section className="rounded-3xl border border-slate-200/80 bg-white p-5 sm:p-6" data-testid="rate-over-time">
          <h2 className="font-display text-xl font-bold text-slate-900">Booking rate over time</h2>
          <p className="text-sm text-slate-500">Practice, then the driving test, then real calls in groups of 3. Dashed lines show where a lesson was kept.</p>
          <RateChart chart={r.chart} />
        </section>
        <OvernightCard />
        <Learned lessons={r.lessons} playbook={r.playbook} learn={r.learn} assistant={r.assistant_name} onChange={load} />
        <RecentCalls calls={r.recent} />
      </main>
    </div>
  );
}
