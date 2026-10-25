import { FastForward, Loader2 } from "lucide-react";
import { ChatBox } from "./ChatBox";

export const RunView = ({ run, shown, assistantName, onFastForward }) => {
  const title = run.kind === "test" ? `Driving test${run.n > 1 ? ` #${run.n}` : ""}` : run.kind === "focus" ? `Round ${run.n} (practice more)` : `Round ${run.n}`;
  const playing = run.conversations.some((c) => (shown[c.conv_id] ?? 0) < c.messages.length) || run.status === "running";
  return (
    <section id={`run-${run.run_id}`} data-testid={`run-${run.run_id}`} className="rounded-panel border border-hairline bg-soft p-4 sm:p-6">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <h2 className="font-display text-xl font-medium tracking-tight text-ink">{title}</h2>
        <div className="flex items-center gap-3 text-sm text-body">
          {run.status === "running" && <span className="flex items-center gap-1.5" data-testid={`run-running-${run.run_id}`}><Loader2 className="h-4 w-4 animate-spin" /> Practising…</span>}
          {run.status === "done" && <span data-testid={`run-summary-${run.run_id}`}>Booked {run.booked} of {run.conversations.length}{run.duration_s ? ` · ${Math.round(run.duration_s)}s` : ""}</span>}
          {run.status === "failed" && <span className="font-medium text-amber-700" data-testid={`run-failed-${run.run_id}`}>{run.error}</span>}
          {run.status === "stopped" && <span className="font-medium text-amber-700" data-testid={`run-stopped-${run.run_id}`}>{run.error}</span>}
          {playing && (
            <button type="button" onClick={() => onFastForward(run.run_id)} data-testid={`fast-forward-${run.run_id}`}
              className="inline-flex items-center gap-1.5 rounded-lg border border-hairline bg-white px-3 py-1.5 text-xs font-semibold text-body hover:bg-soft">
              <FastForward className="h-3.5 w-3.5" /> Fast-forward
            </button>
          )}
        </div>
      </div>
      {run.conversations.length === 0 && run.status === "running" && <p className="text-sm text-body">Getting the customers ready…</p>}
      <div className="grid gap-4 md:grid-cols-2">
        {run.conversations.map((c) => <ChatBox key={c.conv_id} conv={c} shown={shown[c.conv_id] ?? 0} assistantName={assistantName} />)}
      </div>
    </section>
  );
};
