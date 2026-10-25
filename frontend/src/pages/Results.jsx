import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { api, errMsg } from "../lib/api";
import { AppShell, PageHeader, PageSkeleton, Panel } from "../components/app/AppShell";
import { RateChart } from "../components/results/RateChart";
import { Learned } from "../components/results/Learned";
import { RecentCalls } from "../components/results/RecentCalls";
import { OvernightCard } from "../components/results/Overnight";

const usd = (n) => `$${Number(n || 0).toLocaleString(undefined, { maximumFractionDigits: 2 })}`;

const Kpi = ({ label, value, sub, testId }) => (
  <div className="bg-white p-4 sm:p-5">
    <p className="text-sm text-body">{label}</p>
    <p className="mt-1 text-[28px] font-normal leading-tight tracking-[-0.03em] text-ink sm:text-[32px]" data-testid={testId}>{value}</p>
    {sub && <p className="text-xs text-body">{sub}</p>}
  </div>
);

export default function Results() {
  const navigate = useNavigate();
  const [r, setR] = useState(null);
  const load = useCallback(() => api.get("/results").then(({ data }) => setR(data)).catch((e) => toast.error(errMsg(e))), []);
  useEffect(() => { load(); const t = setInterval(load, 10000); return () => clearInterval(t); }, [load]);
  if (!r) return <PageSkeleton testId="results-loading" />;
  const s = r.stats;
  return (
    <AppShell testId="results-page">
      <PageHeader testId="results-title" title="Results" sub={`What ${r.assistant_name}'s real calls have done for ${r.business_name}.`}>
        <button type="button" onClick={() => navigate("/golive")} data-testid="results-golive-button" className="btn btn-primary">Go Live</button>
      </PageHeader>
      <div className="grid grid-cols-2 gap-px overflow-hidden rounded-panel border border-hairline bg-hairline sm:grid-cols-3 lg:grid-cols-5" data-testid="results-kpis">
        <Kpi label="Calls" value={s.calls} sub={s.calls ? `${s.answered} answered` : "No real calls yet"} testId="stat-calls" />
        <Kpi label="Booked" value={s.booked} testId="stat-booked" />
        <Kpi label="Booking rate" value={s.booking_rate === null ? "–" : `${s.booking_rate}%`} sub={s.answered ? "of answered calls" : "No answered calls yet"} testId="stat-rate" />
        <Kpi label="Money collected" value={usd(s.money.total)} sub={`${usd(s.money.today)} today`} testId="stat-money" />
        <Kpi label="Minutes saved" value={s.minutes} sub={`of calling done by ${r.assistant_name}`} testId="stat-minutes" />
      </div>
      <Panel testId="rate-over-time" title="Booking rate over time">
        <p className="-mt-3 text-sm text-body">Practice, then the driving test, then real calls in groups of 3. Dashed lines mark kept lessons.</p>
        <RateChart chart={r.chart} />
      </Panel>
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Learned lessons={r.lessons} playbook={r.playbook} learn={r.learn} assistant={r.assistant_name} onChange={load} />
        <RecentCalls calls={r.recent} />
      </div>
      <OvernightCard />
    </AppShell>
  );
}
