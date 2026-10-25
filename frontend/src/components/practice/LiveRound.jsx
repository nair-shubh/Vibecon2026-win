import { useState } from "react";
import { CheckCircle2, XCircle, Circle, FastForward, Loader2, UserRound } from "lucide-react";

const STEPS = [["opener", "Opener + AI disclosure"], ["need", "Understanding the need"], ["objection", "Handling objections"], ["times", "Offering open times"], ["booking", "Booking"]];
const OUTCOME = { booked: "Booked", not_booked: "Not booked", stopped: "Stopped (asked not to be contacted)", handed_to_owner: "Handed to owner" };

const Persona = ({ c }) => (
  <div className="rounded-panel border border-hairline bg-white p-5" data-testid="persona-card">
    <span className="grid h-10 w-10 place-items-center rounded-full bg-fill text-body"><UserRound className="h-5 w-5" /></span>
    <p className="mt-3 text-lg text-ink">{c.name}</p>
    <p className="eyebrow mt-1 text-quiet">{c.type_label}</p>
    <p className="mt-3 text-[15px] text-body break-words">{c.wants}</p>
  </div>
);

const Score = ({ conv, done }) => {
  const g = done ? conv.grade : null;
  return (
    <div className="rounded-panel border border-hairline bg-white p-5" data-testid={`live-score-${conv.conv_id}`}>
      <p className="eyebrow text-quiet">Score</p>
      <ul className="mt-3 space-y-2.5">
        {STEPS.map(([k, name]) => (
          <li key={k} className="flex items-center gap-2 text-sm" data-testid={`conv-step-${conv.conv_id}-${k}`}>
            {!g ? <Circle className="h-4 w-4 text-hairline" /> : g.steps[k].pass ? <CheckCircle2 className="h-4 w-4 text-ink" /> : <XCircle className="h-4 w-4 text-red-600" />}
            <span className={g ? "text-ink" : "text-quiet"}>{name}</span>
          </li>
        ))}
      </ul>
      <p className="mt-4 border-t border-hairline pt-3 text-sm text-body" data-testid={`conv-factcheck-${conv.conv_id}`}>
        {g ? <>Mistakes caught: <span className="text-ink">{g.mistakes.length}</span> · <span className="text-ink" data-testid={`conv-outcome-${conv.conv_id}`}>{OUTCOME[g.outcome] || "Not booked"}</span></> : "Grading when the chat ends"}
      </p>
      {g?.mistakes.map((m, i) => <p key={i} data-testid={`mistake-caught-${conv.conv_id}-${i}`} className="mt-2 text-sm text-red-700 break-words">{m.text}</p>)}
    </div>
  );
};

const Chat = ({ conv, shown, assistantName }) => {
  const msgs = conv.messages.slice(0, shown);
  const typing = conv.status !== "failed" && (conv.status === "running" || conv.status === "queued" || shown < conv.messages.length);
  return (
    <div className="flex h-[520px] flex-col rounded-panel border border-hairline bg-soft" data-testid={`conversation-${conv.conv_id}`}>
      <ul className="flex-1 space-y-3 overflow-y-auto p-4 sm:p-5">
        {msgs.map((m, i) => (
          <li key={i} data-testid={`chat-msg-${conv.conv_id}-${i}`} className={`max-w-[80%] rounded-2xl px-4 py-2.5 text-[15px] leading-relaxed break-words ${m.role === "assistant" ? "ml-auto bg-ink text-white" : "bg-white text-ink"}`}>
            <span className="mb-0.5 block text-[11px] opacity-60">{m.role === "assistant" ? assistantName : conv.customer.name.split(" ")[0]}</span>{m.text}
          </li>
        ))}
        {typing && <li className="flex items-center gap-2 text-sm text-quiet"><Loader2 className="h-3.5 w-3.5 animate-spin" /> typing…</li>}
        {conv.status === "failed" && <li data-testid={`conv-failed-${conv.conv_id}`} className="text-sm text-amber-700">{conv.error || "Couldn't finish this one"}</li>}
      </ul>
    </div>
  );
};

export const LiveRound = ({ run, shown, assistantName, onFastForward }) => {
  const [pick, setPick] = useState(0);
  const convs = run.conversations;
  const title = run.kind === "test" ? "Driving test" : run.kind === "focus" ? `Round ${run.n} · practice more` : `Round ${run.n}`;
  const playing = convs.some((c) => (shown[c.conv_id] ?? 0) < c.messages.length) || run.status === "running";
  const conv = convs[Math.min(pick, convs.length - 1)];
  return (
    <section data-testid={`run-${run.run_id}`} className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-2xl font-medium tracking-[-0.02em] text-ink">{title}</h2>
        <div className="flex items-center gap-3 text-sm text-body">
          {run.status === "done" && <span data-testid={`run-summary-${run.run_id}`}>Booked {run.booked} of {convs.length}</span>}
          {run.status === "failed" && <span className="text-amber-700" data-testid={`run-failed-${run.run_id}`}>{run.error}</span>}
          {playing && <button type="button" onClick={() => onFastForward(run.run_id)} data-testid={`fast-forward-${run.run_id}`} className="btn btn-outline h-9 px-3 text-sm"><FastForward className="h-4 w-4" /> Fast-forward</button>}
        </div>
      </div>
      {convs.length > 1 && (
        <div className="flex flex-wrap gap-2" data-testid="customer-switcher">
          {convs.map((c, i) => (
            <button key={c.conv_id} type="button" onClick={() => setPick(i)} data-testid={`switch-${c.conv_id}`}
              className={`h-9 rounded-lg border px-3 text-sm ${conv?.conv_id === c.conv_id ? "border-ink text-ink" : "border-hairline text-body hover:bg-soft"}`}>
              {c.customer.name.split(" ")[0]}{c.grade ? (c.grade.outcome === "booked" ? " · booked" : "") : ""}
            </button>
          ))}
        </div>
      )}
      {!conv ? <p className="text-body">Getting the pretend customers ready…</p> : (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
          <div className="lg:col-span-3"><Persona c={conv.customer} /></div>
          <div className="lg:col-span-6"><Chat conv={conv} shown={shown[conv.conv_id] ?? 0} assistantName={assistantName} /></div>
          <div className="lg:col-span-3"><Score conv={conv} done={conv.status === "done" && (shown[conv.conv_id] ?? 0) >= conv.messages.length && !!conv.grade} /></div>
        </div>
      )}
    </section>
  );
};
