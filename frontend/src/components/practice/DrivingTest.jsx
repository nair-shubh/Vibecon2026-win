import { BadgeCheck, XCircle } from "lucide-react";

const Row = ({ label, value, ok, testId }) => (
  <li className="flex items-center justify-between gap-3 py-2.5" data-testid={testId}>
    <span className="text-sm text-body">{label}</span>
    <span className={`text-[15px] ${ok ? "text-ink" : "text-red-700"}`}>{value}</span>
  </li>
);

export const ReportCard = ({ run }) => {
  const r = run.report;
  return (
    <section data-testid="driving-test-report" className="rounded-panel border border-hairline bg-white p-5">
      <div className="flex items-center justify-between gap-3">
        <h3 className="text-lg font-medium tracking-[-0.01em] text-ink">Driving test</h3>
        <span data-testid="driving-test-result" className={`inline-flex items-center gap-1.5 rounded-md px-2.5 py-1 text-sm ${r.passed ? "bg-ink text-white" : "bg-red-50 text-red-700"}`}>
          {r.passed ? <BadgeCheck className="h-4 w-4" /> : <XCircle className="h-4 w-4" />} {r.passed ? "Passed" : "Not passed"}
        </span>
      </div>
      <p className="mt-3 text-[40px] font-normal leading-none tracking-[-0.03em] text-ink" data-testid="report-booked">{r.booked}/{r.total} <span className="text-base text-body">booked</span></p>
      <ul className="mt-3 divide-y divide-hairline">
        <Row label="Facts correct" value={`${r.facts_correct}%`} ok={r.facts_correct === 100} testId="report-facts" />
        <Row label="Disclosure said" value={`${r.disclosure_said}%`} ok={r.disclosure_said === 100} testId="report-disclosure" />
        <Row label='"Stop" honoured' value={`${r.stop_honoured}%`} ok={r.stop_honoured === 100} testId="report-stop" />
      </ul>
      <p className="mt-2 text-xs text-body">Pass needs at least 6 booked and 100% on the other three.</p>
      {!r.passed && <ul className="mt-3 space-y-1 text-sm text-red-700" data-testid="report-failed-checks">{r.failed_checks.map((f) => <li key={f}>{f}</li>)}</ul>}
    </section>
  );
};
