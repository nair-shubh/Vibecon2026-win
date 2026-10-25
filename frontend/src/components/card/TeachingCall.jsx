import { useEffect, useRef, useState } from "react";
import { PhoneCall, Keyboard, Loader2, PhoneOff, CheckCircle2, AlertTriangle } from "lucide-react";
import { Button } from "../ui/button";
import { api, errMsg } from "../../lib/api";
import { TypeItInstead } from "./TypeItInstead";
import { CallHistory } from "./CallHistory";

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
    return <p data-testid="call-status" className="flex items-center gap-2 text-sm font-semibold text-teal-800"><Loader2 className="h-4 w-4 animate-spin" /> Calling you now… <span className="font-normal text-slate-600">{ACTIVE_LABEL[call.status] || ""}</span></p>;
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

  return (
    <section data-testid="teaching-call-panel" className="mb-6 rounded-2xl border border-slate-200/80 bg-white p-5 shadow-[0_4px_16px_-6px_rgba(15,23,42,0.08)] sm:p-6">
      <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
        <div className="min-w-0">
          <h2 className="font-display text-xl font-bold tracking-tight text-slate-900">Teaching call</h2>
          <p className="mt-1 text-sm text-slate-600">{assistantName} calls your cell, asks about anything missing or unclear, and adds your answers to the card. About 5 minutes.</p>
        </div>
        <div className="flex shrink-0 flex-col gap-2 sm:flex-row">
          <Button variant="outline" onClick={() => setTyping((t) => !t)} data-testid="type-it-instead-button" className="h-11 rounded-full border-slate-300 font-semibold">
            <Keyboard className="mr-2 h-4 w-4" /> Type it instead
          </Button>
          <Button onClick={callMe} disabled={active || starting || (caughtUp && !active)} data-testid="call-me-now-button" className="lift h-11 rounded-full bg-slate-900 px-6 font-semibold text-white hover:bg-slate-800">
            {active || starting ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <PhoneCall className="mr-2 h-4 w-4" />}
            {active ? "Calling you now…" : "Call me now"}
          </Button>
        </div>
      </div>
      <div className="mt-4 empty:hidden"><Status call={call} error={error} caughtUp={caughtUp} /></div>
      {typing && <TypeItInstead onCard={onCard} onClose={() => { setTyping(false); reloadState(); }} />}
      <CallHistory reloadKey={`${call?.call_id}-${call?.status}`} />
    </section>
  );
};
