import { API } from "../../lib/api";
import { Transcript } from "./Transcript";
import { Fold } from "../app/AppShell";

const when = (iso) => new Date(iso).toLocaleString([], { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
const STATUS = { no_answer: "No answer", unreachable: "Couldn't reach you", failed: "Not placed", dropped: "Cut off" };
const title = (c) => (c.number ? `Call ${c.number}` : STATUS[c.status] || "Call");

const Recording = ({ call }) => call.has_recording
  ? <audio controls preload="none" src={`${API}/calls/${call.call_id}/recording`} data-testid={`call-history-recording-${call.call_id}`} className="mt-3 w-full" /> : null;

export const LatestCall = ({ call, assistantName }) => {
  const learned = call.merge?.learned || [];
  return (
    <div data-testid="latest-call" className="mt-5 border-t border-hairline pt-5">
      <div className="flex items-baseline justify-between gap-2">
        <p className="text-base text-ink" data-testid={`call-history-title-${call.call_id}`}>Latest: {title(call)}</p>
        <span className="text-sm text-body">{when(call.created_at)}</span>
      </div>
      <Recording call={call} />
      {learned.length > 0 && (
        <div className="mt-4">
          <p className="eyebrow text-quiet">What {assistantName} learned</p>
          <ul className="mt-2 space-y-1.5 text-[15px] text-ink" data-testid={`call-history-learned-${call.call_id}`}>
            {learned.map((f, i) => <li key={i} className="break-words"><span className="text-body">{f.label}:</span> {f.value}</li>)}
          </ul>
        </div>
      )}
    </div>
  );
};

export const CallHistory = ({ calls }) => (
  <Fold title="Call history" count={calls.length} testId="call-history">
    <ul className="space-y-5">
      {calls.map((c) => (
        <li key={c.call_id} data-testid={`call-history-item-${c.call_id}`}>
          <div className="flex items-baseline justify-between gap-2">
            <p className="text-ink">{title(c)}{c.kind !== "initial" && <span className="ml-2 text-xs text-body">({c.kind})</span>}</p>
            <span className="text-sm text-body" data-testid={`call-history-date-${c.call_id}`}>{when(c.created_at)}</span>
          </div>
          <Recording call={c} />
          {(c.merge?.learned || []).length > 0 && <ul className="mt-2 space-y-1 text-sm text-body">{c.merge.learned.map((f, i) => <li key={i} className="break-words">{f.label}: {f.value}</li>)}</ul>}
          {c.transcript_object?.length > 0 && <Transcript lines={c.transcript_object} testId={`call-history-transcript-${c.call_id}`} />}
        </li>
      ))}
    </ul>
  </Fold>
);
