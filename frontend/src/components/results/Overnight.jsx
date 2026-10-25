import { useCallback, useEffect, useState } from "react";
import { Moon, Loader2 } from "lucide-react";
import { toast } from "sonner";
import { api, errMsg } from "../../lib/api";

const when = (iso) => new Date(iso).toLocaleString(undefined, { weekday: "short", month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });

export const OvernightButton = ({ s, onStarted }) => {
  const start = () => api.post("/nightly/run").then(() => { toast.success("Practicing on your hardest calls"); onStarted(); }).catch((e) => toast.error(errMsg(e)));
  return (
    <div className="text-right">
      <button type="button" onClick={start} disabled={!s?.can || s?.running} data-testid="overnight-run-button"
        className="inline-flex h-10 items-center gap-2 rounded-full border border-slate-300 px-5 text-sm font-semibold text-slate-800 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50">
        {s?.running ? <Loader2 className="h-4 w-4 animate-spin" /> : <Moon className="h-4 w-4" />} Practice on my hardest calls
      </button>
      {s && !s.can && <p className="mt-1 text-xs text-slate-500" data-testid="overnight-why">{s.why}</p>}
    </div>
  );
};

export const useNightly = () => {
  const [s, setS] = useState(null);
  const load = useCallback(() => api.get("/nightly").then(({ data }) => setS(data)).catch(() => {}), []);
  useEffect(() => { load(); const t = setInterval(load, 15000); return () => clearInterval(t); }, [load]);
  return [s, load];
};

export const OvernightCard = () => {
  const [s, load] = useNightly();
  const [open, setOpen] = useState(false);
  if (!s) return null;
  const l = s.last;
  return (
    <section data-testid="overnight-card" className="rounded-3xl border border-slate-200/80 bg-white p-5 sm:p-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <h2 className="flex items-center gap-2 font-display text-xl font-bold text-slate-900"><Moon className="h-5 w-5" /> Overnight</h2>
          {!s.can ? <p className="mt-1 text-sm text-slate-500" data-testid="overnight-empty">{s.why}</p>
            : !l ? <p className="mt-1 text-sm text-slate-500" data-testid="overnight-none">No overnight practice yet. It runs around 2am your time.</p>
            : l.status !== "done" ? <p className="mt-1 text-sm text-slate-500">The last overnight practice didn't finish ({when(l.at)}).</p>
            : (
              <>
                <p className="mt-1 text-lg text-slate-800" data-testid="overnight-summary">
                  Practiced {l.n} hard calls. Booking rate on these went from <strong>{l.real_rate}%</strong> to <strong>{l.practice_rate}%</strong>.
                </p>
                <p className="text-xs text-slate-500">real calls → tonight's practice with look-alike pretend customers · {when(l.at)}</p>
              </>
            )}
        </div>
        <OvernightButton s={s} onStarted={load} />
      </div>
      {l?.conversations?.length > 0 && (
        <>
          <button type="button" onClick={() => setOpen(!open)} data-testid="overnight-conversations-toggle" className="mt-3 text-sm font-semibold text-teal-700 hover:underline">
            {open ? "Hide" : "See"} tonight's conversations
          </button>
          {open && (
            <ul className="mt-3 space-y-3" data-testid="overnight-conversations">
              {l.conversations.map((c, i) => (
                <li key={i} className="rounded-2xl bg-slate-50 p-3 text-sm">
                  <p className="font-semibold text-slate-800">{c.customer.name} · {c.customer.type_label} · {c.grade?.outcome === "booked" ? "Booked" : "Not booked"}</p>
                  <div className="mt-2 space-y-1">{c.messages.map((m, j) => <p key={j} className="break-words"><span className="font-semibold">{m.role === "assistant" ? "Ava" : "Customer"}:</span> {m.text}</p>)}</div>
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </section>
  );
};
