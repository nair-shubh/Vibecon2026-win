import { BadgeCheck, XCircle } from "lucide-react";

const Cell = ({ label, value, ok, testId }) => (
  <div className="rounded-panel border border-hairline p-4" data-testid={testId}>
    <p className="text-sm text-body">{label}</p>
    <p className={`mt-1 text-[32px] font-normal leading-none tracking-[-0.03em] ${ok ? "text-ink" : "text-red-700"}`}>{value}</p>
  </div>
);

export const ReportCard = ({ run }) => {
  const r = run.report;
  return (
    <section data-testid="driving-test-report" className="rounded-panel border border-hairline bg-white p-6 sm:p-8">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-2xl font-medium tracking-[-0.02em] text-ink">Driving test</h2>
        <span data-testid="driving-test-result" className={`inline-flex h-11 items-center gap-2 rounded-lg px-4 text-lg font-medium ${r.passed ? "bg-ink text-white" : "bg-red-50 text-red-700"}`}>
          {r.passed ? <BadgeCheck className="h-5 w-5" /> : <XCircle className="h-5 w-5" />} {r.passed ? "PASS" : "FAIL"}
        </span>
      </div>
      <div className="mt-6 grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Cell label="Booked" value={`${r.booked}/${r.total}`} ok={r.booked >= 6} testId="report-booked" />
        <Cell label="Facts correct" value={`${r.facts_correct}%`} ok={r.facts_correct === 100} testId="report-facts" />
        <Cell label="Disclosure said" value={`${r.disclosure_said}%`} ok={r.disclosure_said === 100} testId="report-disclosure" />
        <Cell label='"Stop" honoured' value={`${r.stop_honoured}%`} ok={r.stop_honoured === 100} testId="report-stop" />
      </div>
      <p className="mt-3 text-sm text-body">Pass needs 6+ booked and 100% on the other three.</p>
      {!r.passed && <ul className="mt-3 space-y-1 text-sm text-red-700" data-testid="report-failed-checks">{r.failed_checks.map((f) => <li key={f}>{f}</li>)}</ul>}
    </section>
  );
};
