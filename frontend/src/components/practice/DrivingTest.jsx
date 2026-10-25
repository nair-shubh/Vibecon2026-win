import { useNavigate } from "react-router-dom";
import { BadgeCheck, XCircle, Rocket, Lock } from "lucide-react";
import { toast } from "sonner";
import { api, errMsg } from "../../lib/api";

const Row = ({ label, value, ok, testId }) => (
  <li className="flex items-center justify-between gap-3 border-b border-slate-100 py-2 last:border-0" data-testid={testId}>
    <span className="text-sm text-slate-600">{label}</span>
    <span className={`text-sm font-bold ${ok ? "text-emerald-700" : "text-red-600"}`}>{value}</span>
  </li>
);

export const ReportCard = ({ run }) => {
  const r = run.report;
  return (
    <section data-testid="driving-test-report" className="rounded-3xl border border-slate-200/80 bg-white p-5 sm:p-6">
      <div className="flex items-center justify-between gap-3">
        <h3 className="font-display text-lg font-bold text-slate-900">Driving test report card</h3>
        <span data-testid="driving-test-result" className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-sm font-bold ${r.passed ? "bg-emerald-100 text-emerald-800" : "bg-red-100 text-red-700"}`}>
          {r.passed ? <BadgeCheck className="h-4 w-4" /> : <XCircle className="h-4 w-4" />} {r.passed ? "Pass" : "Fail"}
        </span>
      </div>
      <ul className="mt-3">
        <Row label="Booked" value={`${r.booked}/${r.total}`} ok={r.booked >= 6} testId="report-booked" />
        <Row label="Facts correct" value={`${r.facts_correct}%`} ok={r.facts_correct === 100} testId="report-facts" />
        <Row label="Disclosure said" value={`${r.disclosure_said}%`} ok={r.disclosure_said === 100} testId="report-disclosure" />
        <Row label='"Stop" honoured' value={`${r.stop_honoured}%`} ok={r.stop_honoured === 100} testId="report-stop" />
      </ul>
      <p className="mt-3 text-xs text-slate-500">Pass needs at least 6 booked and 100% on the other three.</p>
      {!r.passed && (
        <ul className="mt-3 space-y-1 text-sm font-medium text-red-700" data-testid="report-failed-checks">
          {r.failed_checks.map((f) => <li key={f}>{f}</li>)}
        </ul>
      )}
    </section>
  );
};

export const GoLive = ({ golive }) => {
  const navigate = useNavigate();
  const go = () => api.post("/practice/go-live").then(() => navigate("/golive")).catch((e) => toast.error(errMsg(e)));
  return (
    <div className="flex flex-col items-start gap-2 sm:items-end">
      <button type="button" onClick={go} disabled={!golive.enabled} data-testid="go-live-button"
        className="inline-flex h-11 items-center gap-2 rounded-full bg-slate-900 px-6 text-sm font-semibold text-white hover:bg-slate-800 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500">
        {golive.enabled ? <Rocket className="h-4 w-4" /> : <Lock className="h-4 w-4" />} Go Live
      </button>
      {!golive.enabled && <p data-testid="go-live-locked" className="text-xs font-medium text-slate-500">{golive.message}</p>}
    </div>
  );
};
