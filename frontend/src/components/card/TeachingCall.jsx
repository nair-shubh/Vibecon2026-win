import { useEffect, useRef, useState } from "react";
import { PhoneCall, Keyboard, Loader2, PhoneOff, CheckCircle2, AlertTriangle } from "lucide-react";
import { api, errMsg } from "../../lib/api";
import { TypeItInstead } from "./TypeItInstead";
import { CallHistory, LatestCall } from "./CallHistory";

const ACTIVE_LABEL = { dialing: "Dialing…", ringing: "Ringing your phone…", in_progress: "On the call", processing: "Adding your answers to the card…" };
const time = (iso) => new Date(iso).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });

const useCallState = (onCallDone) => {
  const [state, setState] = useState(null);
  const wasActive = useRef(false);
  const load = () => api.get("/calls/state").then(({ data }) => setState(data)).catch(() => {});
  useEffect(() => { load(); }, []);
  const latest = state?.latest;
  const active = !!latest?.active || latest?.status === "processing";
  useEffect(() => {
    if (wasActive.current && !active) onCallDone();
    wasActive.current = active;
    if (!active && !latest?.retry_pending) return;
    const t = setInterval(load, active ? 2500 : 15000);
    return () => clearInterval(t);
  }, [active, latest?.retry_pending, latest?.call_id]); // eslint-disable-line react-hooks/exhaustive-deps
  return { state, setState, active, load };
};

const Status = ({ call, error, caughtUp }) => {
  if (error) return <p data-testid="call-error" className="flex items-center gap-2 text-sm font-medium text-red-600"><AlertTriangle className="h-4 w-4 shrink-0" /> {error}</p>;
  if (caughtUp && !call?.active) return <p data-testid="call-all-caught-up" className="flex items-center gap-2 text-sm font-medium text-emerald-700"><CheckCircle2 className="h-4 w-4" /> All caught up. Nothing left to ask.</p>;
  if (!call) return null;
  if (call.active || call.status === "processing")
    return <p data-testid="call-status" className="flex items-center gap-2 text-sm font-semibold text-ink"><Loader2 className="h-4 w-4 animate-spin" /> Calling you now… <span className="font-normal text-body">{ACTIVE_LABEL[call.status] || ""}</span></p>;
  if (call.status === "no_answer" && call.retry_pending)
    return <p data-testid="call-status" className="flex items-center gap-2 text-sm font-medium text-amber-700"><PhoneOff className="h-4 w-4" /> No answer. I'll try again at {time(call.retry_at)}.</p>;
  if (call.status === "completed")
    return <p data-testid="call-status" className="flex items-center gap-2 text-sm font-medium text-emerald-700"><CheckCircle2 className="h-4 w-4" /> Call finished {time(call.ended_at)}. Your answers are on the card below.</p>;
  if (call.message) return <p data-testid="call-status" className="flex items-center gap-2 text-sm font-medium text-amber-700"><AlertTriangle className="h-4 w-4 shrink-0" /> {call.message}</p>;
  return null;
};

export const TeachingCall = ({ assistantName, onCard, reloadCard }) => {
  const { state, setState, active, load: reloadState } = useCallState(reloadCard);
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState(null);
  const [typing, setTyping] = useState(false);
  const call = state?.latest;
  const caughtUp = state?.remaining === 0;

  const callMe = async () => {
    setStarting(true);
    setError(null);
    try {
      const { data } = await api.post("/calls/start");
      setState((s) => ({ ...s, latest: data }));
    } catch (e) {
      setError(errMsg(e, "We couldn't place the call. Try again or type it instead."));
    } finally {
      setStarting(false);
    }
  };

  const [history, setHistory] = useState([]);
  useEffect(() => { api.get("/calls/history").then(({ data }) => setHistory(data.calls.filter((c) => !c.active && c.status !== "processing"))).catch(() => {}); }, [call?.call_id, call?.status]);

  return (
    <section data-testid="teaching-call-panel" className="rounded-panel border border-hairline bg-white p-6">
      <h2 className="text-xl font-medium tracking-[-0.01em] text-ink">Teaching call</h2>
      <p className="mt-1 text-[15px] text-body">{assistantName} calls your cell and asks what's open. About 5 minutes.</p>
      <button type="button" onClick={callMe} disabled={active || starting || (caughtUp && !active)} data-testid="call-me-now-button" className="btn btn-lg btn-outline mt-5 w-full">
        {active || starting ? <Loader2 className="h-4 w-4 animate-spin" /> : <PhoneCall className="h-4 w-4" />}
        {active ? "Calling you now…" : "Call me now"}
      </button>
      <button type="button" onClick={() => setTyping((t) => !t)} data-testid="type-it-instead-button" className="mt-3 inline-flex items-center gap-1.5 text-sm text-body hover:text-ink">
        <Keyboard className="h-3.5 w-3.5" /> Type it instead
      </button>
      <div className="mt-4 empty:hidden"><Status call={call} error={error} caughtUp={caughtUp} /></div>
      {typing && <TypeItInstead onCard={onCard} onClose={() => { setTyping(false); reloadState(); }} />}
      {history[0] && <LatestCall call={history[0]} assistantName={assistantName} />}
      {history.length > 1 && <div className="mt-5"><CallHistory calls={history.slice(1)} /></div>}
    </section>
  );
};
