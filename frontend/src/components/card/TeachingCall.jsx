import { useEffect, useRef, useState } from "react";
import { PhoneCall, Keyboard, Loader2, PhoneOff, CheckCircle2, AlertTriangle } from "lucide-react";
import { api, errMsg } from "../../lib/api";
import { TypeItInstead } from "./TypeItInstead";
import { CallHistory, LatestCall } from "./CallHistory";

const ACTIVE_LABEL = { dialing: "Dialing…", ringing: "Ringing your phone…", in_progress: "On the call", processing: "Adding your answers to the card…" };
const time = (iso) => new Date(iso).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
const fmt = (e164) => (e164 && e164.startsWith("+1") && e164.length === 12 ? `(${e164.slice(2, 5)}) ${e164.slice(5, 8)}-${e164.slice(8)}` : e164);

export const useTeachingCall = (onCallDone) => {
  const [state, setState] = useState(null);
  const [starting, setStarting] = useState(false);
  const [error, setError] = useState(null);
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
  const saveNumber = async (cell) => {
    const { data } = await api.post("/calls/number", { cell_phone: cell });
    setState((s) => ({ ...s, ...data }));
  };
  return { state, active, starting, error, callMe, saveNumber, load };
};

const NumberField = ({ initial, onSave, label, onDone }) => {
  const [v, setV] = useState(initial || "");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState(null);
  const save = async () => {
    setBusy(true);
    setErr(null);
    try { await onSave(v); onDone?.(); } catch (e) { setErr(errMsg(e, "Enter a valid phone number")); } finally { setBusy(false); }
  };
  return (
    <div className="mt-3" data-testid="cell-number-form">
      <div className="flex max-w-md gap-2">
        <input value={v} onChange={(e) => setV(e.target.value)} placeholder="Your cell, e.g. (628) 555-0123" inputMode="tel" autoComplete="tel"
          data-testid="cell-number-input" className="h-12 flex-1 rounded-lg border border-hairline bg-white px-3 text-base text-ink outline-none focus:border-ink" />
        <button type="button" onClick={save} disabled={busy || !v.trim()} data-testid="cell-number-save-button" className="btn btn-primary h-12">{busy && <Loader2 className="h-4 w-4 animate-spin" />}{label}</button>
      </div>
      {err && <p className="mt-1 text-sm text-red-700" data-testid="cell-number-error">{err}</p>}
    </div>
  );
};

export const CallHero = ({ tc, assistantName, primary }) => {
  const [editing, setEditing] = useState(false);
  const num = tc.state?.dial_number;
  if (tc.state && !num) return <NumberField label="Save and call me" onSave={async (v) => { await tc.saveNumber(v); await tc.callMe(); }} />;
  return (
    <div className="flex flex-col items-start gap-2">
      <button type="button" onClick={tc.callMe} disabled={tc.active || tc.starting} data-testid="call-me-now-button" className={`btn btn-lg ${primary ? "btn-primary" : "btn-outline"}`}>
        {tc.active || tc.starting ? <Loader2 className="h-4 w-4 animate-spin" /> : <PhoneCall className="h-4 w-4" />}
        {tc.active ? "Calling you now…" : "Call me now"}
      </button>
      {num && (
        <p className="text-sm text-body" data-testid="dial-number-line">
          {assistantName} will call <span className="text-ink" data-testid="dial-number">{fmt(num)}</span> ·{" "}
          <button type="button" onClick={() => setEditing((e) => !e)} data-testid="change-number-button" className="underline-offset-4 hover:text-ink hover:underline">Change</button>
        </p>
      )}
      {editing && <NumberField initial={fmt(num)} label="Save" onSave={tc.saveNumber} onDone={() => setEditing(false)} />}
    </div>
  );
};

const Status = ({ call, error }) => {
  if (error) return <p data-testid="call-error" className="flex items-center gap-2 text-sm font-medium text-red-600"><AlertTriangle className="h-4 w-4 shrink-0" /> {error}</p>;
  if (!call) return null;
  const to = call.to_number ? ` (${fmt(call.to_number)})` : "";
  if (call.active || call.status === "processing")
    return <p data-testid="call-status" className="flex items-center gap-2 text-sm font-semibold text-ink"><Loader2 className="h-4 w-4 animate-spin" /> Calling you now{to}… <span className="font-normal text-body">{ACTIVE_LABEL[call.status] || ""}</span></p>;
  if (call.status === "no_answer" && call.retry_pending)
    return <p data-testid="call-status" className="flex items-center gap-2 text-sm font-medium text-amber-700"><PhoneOff className="h-4 w-4" /> {call.message || "No answer"}{to}. I'll try again at {time(call.retry_at)}.</p>;
  if (call.status === "completed")
    return <p data-testid="call-status" className="flex items-center gap-2 text-sm font-medium text-emerald-700"><CheckCircle2 className="h-4 w-4" /> Call finished {time(call.ended_at)}. Your answers are on the card below.</p>;
  if (call.message) return <p data-testid="call-status" className="flex items-center gap-2 text-sm font-medium text-amber-700"><AlertTriangle className="h-4 w-4 shrink-0" /> {call.message}{to}</p>;
  return null;
};

export const TeachingCall = ({ tc, assistantName, onCard }) => {
  const [typing, setTyping] = useState(false);
  const call = tc.state?.latest;
  const caughtUp = tc.state?.remaining === 0;
  const [history, setHistory] = useState([]);
  useEffect(() => { api.get("/calls/history").then(({ data }) => setHistory(data.calls.filter((c) => !c.active && c.status !== "processing"))).catch(() => {}); }, [call?.call_id, call?.status]);
  return (
    <section data-testid="teaching-call-panel" className="rounded-panel border border-hairline bg-white p-6">
      <h2 className="text-xl font-medium tracking-[-0.01em] text-ink">Teaching call</h2>
      <p className="mt-1 text-[15px] text-body" data-testid="call-purpose">{caughtUp ? `Nothing open. ${assistantName} does a quick check-in: confirms key facts, asks what's new.` : `${assistantName} calls your cell and asks what's open. About 5 minutes.`}</p>
      <div className="mt-4 empty:hidden"><Status call={call} error={tc.error} /></div>
      <button type="button" onClick={() => setTyping((t) => !t)} data-testid="type-it-instead-button" className="mt-3 inline-flex items-center gap-1.5 text-sm text-body hover:text-ink">
        <Keyboard className="h-3.5 w-3.5" /> Type it instead
      </button>
      {typing && <TypeItInstead onCard={onCard} onClose={() => { setTyping(false); tc.load(); }} />}
      {history[0] && <LatestCall call={history[0]} assistantName={assistantName} />}
      {history.length > 1 && <div className="mt-5"><CallHistory calls={history.slice(1)} /></div>}
    </section>
  );
};
