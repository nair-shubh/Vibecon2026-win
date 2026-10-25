import { API } from "../../lib/api";

const OUTCOME = { booked: "Booked", callback: "Call back later", not_interested: "Not interested", no_answer: "No answer", dnc: "Do Not Call" };

export const LatestRealCall = ({ c }) => (
  <section data-testid="latest-call" className="rounded-panel border border-hairline bg-white p-6 sm:p-8">
    <p className="eyebrow text-quiet">Latest call · {c.ended_label}</p>
    <div className="mt-2 flex flex-wrap items-baseline justify-between gap-3">
      <h2 className="text-2xl font-medium tracking-[-0.02em] text-ink" data-testid="latest-call-name">{c.person_name}</h2>
      <span className={`rounded-lg px-3 py-1 text-[15px] ${c.outcome === "booked" ? "bg-ink text-white" : "bg-fill text-ink"}`} data-testid="latest-call-outcome">{OUTCOME[c.outcome] || c.outcome}</span>
    </div>
    {c.summary && <p className="mt-3 break-words text-lg text-body" data-testid="latest-call-summary">{c.summary}</p>}
    {c.has_recording ? <audio controls preload="none" src={`${API}/golive/calls/${c.call_id}/recording`} className="mt-5 w-full" data-testid="latest-call-recording" />
      : <p className="mt-4 text-sm text-body">No recording for this call.</p>}
  </section>
);
