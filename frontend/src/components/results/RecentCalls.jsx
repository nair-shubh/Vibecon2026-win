import { CheckCircle2, XCircle } from "lucide-react";
import { API } from "../../lib/api";

const STEPS = [["opener", "Opener + AI disclosure"], ["need", "Understanding the need"], ["objection", "Handling objections"], ["times", "Offering specific times"], ["booking", "Booking"]];
const OUTCOME = { booked: "Booked", callback: "Call back later", not_interested: "Not interested", no_answer: "No answer", dnc: "Do Not Call" };

const CallRow = ({ c }) => (
  <li data-testid={`recent-call-${c.call_id}`} className="rounded-2xl border border-slate-200 bg-white p-4">
    <div className="flex flex-wrap items-baseline justify-between gap-2">
      <p className="font-semibold text-slate-900">{c.person_name}{c.direction === "inbound" && <span className="ml-2 rounded-full bg-indigo-100 px-2 py-0.5 text-xs font-semibold text-indigo-800" data-testid={`incoming-badge-${c.call_id}`}>Incoming</span>}{c.self_test && <span className="ml-2 text-xs font-normal text-slate-500">(your test call)</span>}</p>
      <p className="text-xs text-slate-500">{c.ended_label}</p>
    </div>
    <p className="mt-1 text-sm"><span className="font-semibold text-slate-800" data-testid={`recent-outcome-${c.call_id}`}>{OUTCOME[c.outcome] || c.outcome}</span>
      {c.summary && <span className="text-slate-600"> · {c.summary}</span>}</p>
    {c.has_recording && <audio controls preload="none" src={`${API}/golive/calls/${c.call_id}/recording`} className="mt-3 w-full" />}
    {c.grade ? (
      <ul className="mt-3 space-y-1">
        {STEPS.map(([k, name]) => (
          <li key={k} className="flex gap-2 text-sm" data-testid={`recent-step-${c.call_id}-${k}`}>
            {c.grade.steps[k].pass ? <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" /> : <XCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-500" />}
            <span className="min-w-0 break-words"><span className="font-semibold text-slate-800">{name}.</span> <span className="text-slate-600">{c.grade.steps[k].reason}</span></span>
          </li>
        ))}
        {c.grade.lost_at && <li className="text-sm font-medium text-amber-800" data-testid={`recent-lost-${c.call_id}`}>Lost at: {STEPS.find(([k]) => k === c.grade.lost_at)?.[1]}</li>}
      </ul>
    ) : <p className="mt-2 text-xs text-slate-500">{c.outcome === "no_answer" ? "Nothing to grade: no one answered." : "Grading this call…"}</p>}
  </li>
);

export const RecentCalls = ({ calls }) => (
  <section data-testid="recent-calls">
    <h2 className="mb-3 font-display text-xl font-bold text-slate-900">Recent calls</h2>
    {calls.length === 0 ? <p className="text-sm text-slate-500" data-testid="recent-empty">No real calls yet.</p>
      : <ul className="space-y-3">{calls.map((c) => <CallRow key={c.call_id} c={c} />)}</ul>}
  </section>
);
