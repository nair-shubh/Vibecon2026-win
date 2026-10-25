import { useState } from "react";
import { CheckCircle2, XCircle, Circle, UserRound } from "lucide-react";

const STEPS = [["opener", "Opener + AI disclosure"], ["need", "Understanding the need"], ["objection", "Handling objections"], ["times", "Offering open times"], ["booking", "Booking"]];
const SPEEDS = [["1x", "1x"], ["2x", "2x"], ["ff", "Fast-forward"], ["skip", "Skip to result"]];

const Persona = ({ c }) => (
  <div className="rounded-panel border border-hairline bg-white p-5" data-testid="persona-card">
    <span className="grid h-10 w-10 place-items-center rounded-full bg-fill text-body"><UserRound className="h-5 w-5" /></span>
    <p className="mt-3 text-lg text-ink">{c.name}</p>
    <p className="eyebrow mt-1 text-quiet">{c.type_label}</p>
    <p className="mt-3 text-[15px] text-body break-words">{c.wants}</p>
  </div>
);

const Score = ({ conv, g }) => (
  <div className="rounded-panel border border-hairline bg-white p-4" data-testid={`live-score-${conv.conv_id}`}>
    <ul className="space-y-2.5">
      {STEPS.map(([k, name]) => (
        <li key={k} className="flex items-center gap-2 text-[13px]" data-testid={`conv-step-${conv.conv_id}-${k}`}>
          {!g ? <Circle className="h-4 w-4 shrink-0 text-hairline" /> : g.steps[k].pass ? <CheckCircle2 className="h-4 w-4 shrink-0 text-ink" /> : <XCircle className="h-4 w-4 shrink-0 text-red-600" />}
          <span className={g ? "text-ink" : "text-quiet"}>{name}</span>
        </li>
      ))}
    </ul>
    <p className="mt-3 border-t border-hairline pt-3 text-[13px] text-body" data-testid={`conv-factcheck-${conv.conv_id}`}>Mistakes: <span className="text-ink">{g ? g.mistakes.length : "–"}</span></p>
  </div>
);

const why = (g) => {
  if (g.outcome === "booked") return `Booked - ${g.steps.booking.reason}`;
  if (g.outcome === "stopped") return "Not booked - they asked not to be contacted, and Ava stopped.";
  const miss = Object.values(g.steps).find((s) => !s.pass);
  return `Not booked - ${miss ? miss.reason : "no time was agreed."}`;
};

const Typing = () => (
  <li className="flex w-fit gap-1 rounded-2xl bg-white px-4 py-3" data-testid="typing-indicator">
    {[0, 1, 2].map((i) => <span key={i} className="h-2 w-2 animate-bounce rounded-full bg-quiet" style={{ animationDelay: `${i * 150}ms` }} />)}
  </li>
);

const Chat = ({ conv, shown, assistantName, g }) => {
  const msgs = conv.messages.slice(0, shown);
  const typing = conv.status !== "failed" && (conv.status === "running" || conv.status === "queued" || shown < conv.messages.length);
  const nextIsAva = (conv.messages[shown]?.role || (msgs.length % 2 === 0 ? "assistant" : "customer")) === "assistant";
  return (
    <div className="flex h-[560px] flex-col rounded-panel border border-hairline bg-soft" data-testid={`conversation-${conv.conv_id}`}>
      <ul className="flex flex-1 flex-col gap-3 overflow-y-auto p-5">
        {msgs.map((m, i) => (
          <li key={i} data-testid={`chat-msg-${conv.conv_id}-${i}`} className={`max-w-[78%] rounded-2xl px-4 py-2.5 text-[15px] leading-relaxed break-words ${m.role === "assistant" ? "self-end bg-ink text-white" : "self-start bg-white text-ink"}`}>
            <span className="mb-0.5 block text-[11px] opacity-60">{m.role === "assistant" ? assistantName : conv.customer.name.split(" ")[0]}</span>{m.text}
          </li>
        ))}
        {typing && <div className={nextIsAva ? "self-end" : "self-start"}><Typing /></div>}
        {conv.status === "failed" && <li data-testid={`conv-failed-${conv.conv_id}`} className="text-sm text-amber-700">{conv.error || "Couldn't finish this one"}</li>}
      </ul>
      {g && <p data-testid={`conv-outcome-${conv.conv_id}`} className={`border-t border-hairline px-5 py-3 text-[15px] ${g.outcome === "booked" ? "text-ink" : "text-body"}`}>{why(g)}</p>}
    </div>
  );
};

export const LiveRound = ({ run, shown, assistantName, speed, onSpeed }) => {
  const [pick, setPick] = useState(0);
  const convs = run.conversations;
  const title = run.kind === "test" ? "Driving test" : run.kind === "focus" ? `Round ${run.n} · practice more` : `Round ${run.n}`;
  const conv = convs[Math.min(pick, convs.length - 1)];
  const seen = conv ? shown[conv.conv_id] ?? 0 : 0;
  const g = conv && conv.status === "done" && seen >= conv.messages.length ? conv.grade : null;
  return (
    <section data-testid={`run-${run.run_id}`} className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-2xl font-medium tracking-[-0.02em] text-ink">{title}{run.status === "done" && <span className="ml-3 text-base font-normal text-body" data-testid={`run-summary-${run.run_id}`}>Booked {run.booked} of {convs.length}</span>}</h2>
        <div className="flex rounded-lg border border-hairline p-0.5" data-testid="speed-control">
          {SPEEDS.map(([k, label]) => (
            <button key={k} type="button" onClick={() => onSpeed(k, run.run_id)} data-testid={`speed-${k}`}
              className={`h-8 rounded-md px-3 text-sm transition-colors ${speed === k ? "bg-ink text-white" : "text-body hover:text-ink"}`}>{label}</button>
          ))}
        </div>
      </div>
      {run.status === "failed" && <p className="text-sm text-amber-700" data-testid={`run-failed-${run.run_id}`}>{run.error}</p>}
      {run.status === "stopped" && <p className="text-sm text-amber-700" data-testid={`run-stopped-${run.run_id}`}>{run.error}</p>}
      {convs.length > 1 && (
        <div className="flex flex-wrap gap-2" data-testid="customer-switcher">
          {convs.map((c, i) => (
            <button key={c.conv_id} type="button" onClick={() => setPick(i)} data-testid={`switch-${c.conv_id}`}
              className={`h-9 rounded-lg border px-3 text-sm ${conv?.conv_id === c.conv_id ? "border-ink text-ink" : "border-hairline text-body hover:bg-soft"}`}>
              {c.customer.name.split(" ")[0]}{c.grade && (shown[c.conv_id] ?? 0) >= c.messages.length ? (c.grade.outcome === "booked" ? " · booked" : " · not booked") : ""}
            </button>
          ))}
        </div>
      )}
      {!conv ? <p className="text-body">Getting the pretend customers ready…</p> : (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
          <div className="lg:col-span-3"><Persona c={conv.customer} /></div>
          <div className="lg:col-span-7"><Chat conv={conv} shown={seen} assistantName={assistantName} g={g} /></div>
          <div className="lg:col-span-2"><Score conv={conv} g={g} /></div>
        </div>
      )}
    </section>
  );
};
