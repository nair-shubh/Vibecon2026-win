import { useEffect, useState } from "react";
import { History } from "lucide-react";
import { api, API } from "../../lib/api";
import { Transcript } from "./Transcript";

const when = (iso) => new Date(iso).toLocaleString([], { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
const STATUS = { no_answer: "No answer", unreachable: "Couldn't reach you", failed: "Not placed", dropped: "Cut off" };

const CallItem = ({ call }) => {
  const learned = call.merge?.learned || [];
  return (
    <li data-testid={`call-history-item-${call.call_id}`} className="rounded-xl border border-slate-200 p-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <p className="font-semibold text-slate-900" data-testid={`call-history-title-${call.call_id}`}>
          {call.number ? `Call ${call.number}` : STATUS[call.status] || "Call"}
          {call.kind !== "initial" && <span className="ml-2 text-xs font-medium text-slate-500">({call.kind})</span>}
        </p>
        <span className="text-xs text-slate-500" data-testid={`call-history-date-${call.call_id}`}>{when(call.created_at)}</span>
      </div>
      {call.has_recording && (
        <audio controls preload="none" src={`${API}/calls/${call.call_id}/recording`} data-testid={`call-history-recording-${call.call_id}`} className="mt-3 w-full" />
      )}
      {learned.length > 0 && (
        <ul className="mt-3 space-y-1 text-sm text-slate-700" data-testid={`call-history-learned-${call.call_id}`}>
          {learned.map((f, i) => <li key={i} className="break-words"><span className="font-medium">{f.label}:</span> {f.value}</li>)}
        </ul>
      )}
      {call.transcript_object?.length > 0 && <Transcript lines={call.transcript_object} testId={`call-history-transcript-${call.call_id}`} />}
    </li>
  );
};

export const CallHistory = ({ reloadKey }) => {
  const [calls, setCalls] = useState([]);
  useEffect(() => { api.get("/calls/history").then(({ data }) => setCalls(data.calls)).catch(() => {}); }, [reloadKey]);
  const done = calls.filter((c) => !c.active && c.status !== "processing");
  if (!done.length) return null;
  return (
    <div className="mt-5" data-testid="call-history">
      <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold uppercase tracking-wide text-slate-500"><History className="h-4 w-4" /> Call history</h3>
      <ul className="space-y-3">{done.map((c) => <CallItem key={c.call_id} call={c} />)}</ul>
    </div>
  );
};
