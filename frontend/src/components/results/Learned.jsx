import { Check, Undo2, Quote } from "lucide-react";
import { toast } from "sonner";
import { api, API, errMsg } from "../../lib/api";

const STATE = { proposed: ["New, not kept yet", "bg-amber-100 text-amber-800"], kept: ["Kept", "bg-emerald-100 text-emerald-800"],
  undone: ["Undone", "bg-slate-100 text-slate-600"] };

const Citation = ({ c }) => (
  <li className="rounded-xl bg-slate-50 p-3 text-sm" data-testid={`citation-${c.call_id}`}>
    <p className="flex gap-2 text-slate-700"><Quote className="mt-0.5 h-3.5 w-3.5 shrink-0 text-slate-400" /><span className="break-words">“{c.quote}”</span></p>
    <p className="mt-1 text-xs text-slate-500">From the call with {c.person_name || "a customer"}</p>
    {c.has_recording && <audio controls preload="none" src={`${API}/golive/calls/${c.call_id}/recording`} className="mt-2 w-full" />}
  </li>
);

const LessonCard = ({ l, onChange }) => {
  const act = (a) => api.post(`/playbook/lessons/${l.lesson_id}/${a}`).then(onChange).catch((e) => toast.error(errMsg(e)));
  const [label, cls] = STATE[l.status] || STATE.proposed;
  return (
    <li data-testid={`learned-${l.lesson_id}`} className="rounded-2xl border border-slate-200 bg-white p-4">
      <div className="flex items-start gap-3">
        <p className="min-w-0 flex-1 font-medium text-slate-900 break-words">{l.text}</p>
        {l.status !== "kept" && <button type="button" onClick={() => act("keep")} aria-label="Keep lesson" data-testid={`learned-keep-${l.lesson_id}`}
          className="grid h-8 w-8 shrink-0 place-items-center rounded-full bg-emerald-600 text-white hover:bg-emerald-700"><Check className="h-4 w-4" /></button>}
        {l.status !== "undone" && <button type="button" onClick={() => act("undo")} aria-label="Undo lesson" data-testid={`learned-undo-${l.lesson_id}`}
          className="grid h-8 w-8 shrink-0 place-items-center rounded-full border border-slate-300 text-slate-600 hover:bg-slate-100"><Undo2 className="h-4 w-4" /></button>}
      </div>
      <div className="mt-2 flex flex-wrap gap-2 text-xs">
        <span className={`rounded-full px-2.5 py-0.5 font-semibold ${cls}`} data-testid={`learned-state-${l.lesson_id}`}>{label}</span>
        <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-slate-600">From {l.source === "real_calls" ? "real calls" : l.source === "overnight" ? "overnight practice" : "practice"}</span>
        {l.kept_version && <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-slate-600">Added in v{l.kept_version}</span>}
      </div>
      {l.citations?.length > 0 && <ul className="mt-3 space-y-2">{l.citations.map((c, i) => <Citation key={i} c={c} />)}</ul>}
      {l.status !== "proposed" && <p className="mt-3 text-sm text-slate-600" data-testid={`learned-effect-${l.lesson_id}`}>Effect on real calls: {l.effect.text}</p>}
    </li>
  );
};

export const Learned = ({ lessons, playbook, learn, assistant, onChange }) => {
  const doLearn = () => api.post("/results/learn").then(({ data }) => { toast.success(data.message); onChange(); }).catch((e) => toast.error(errMsg(e)));
  const restore = (v) => api.post(`/playbook/restore/${v}`).then(onChange).catch((e) => toast.error(errMsg(e)));
  return (
    <section data-testid="what-learned" className="rounded-3xl border border-slate-200/80 bg-white p-5 sm:p-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="font-display text-xl font-bold text-slate-900">What {assistant} learned</h2>
          <p className="text-sm text-slate-500" data-testid="playbook-version">{playbook.version ? `Playbook version ${playbook.version}` : "No lessons kept yet"}</p>
        </div>
        <div className="text-right">
          <button type="button" onClick={doLearn} disabled={!learn.can} data-testid="learn-button"
            className="h-10 rounded-full bg-teal-700 px-5 text-sm font-semibold text-white hover:bg-teal-800 disabled:cursor-not-allowed disabled:bg-slate-300">Learn from my calls</button>
          {!learn.can && <p className="mt-1 max-w-xs text-xs text-slate-500" data-testid="learn-why">{learn.why}</p>}
        </div>
      </div>
      {lessons.length === 0 ? <p className="mt-4 text-sm text-slate-500" data-testid="lessons-empty">No lessons yet.</p>
        : <ul className="mt-4 space-y-3">{lessons.map((l) => <LessonCard key={l.lesson_id} l={l} onChange={onChange} />)}</ul>}
      {playbook.versions.length > 1 && (
        <details className="mt-5 text-sm" data-testid="playbook-versions">
          <summary className="cursor-pointer font-semibold text-slate-700">Earlier versions</summary>
          <ul className="mt-2 space-y-1.5">
            {playbook.versions.map((v) => (
              <li key={v.v} className="flex flex-wrap items-center gap-2 text-slate-600">
                <span className="font-semibold text-slate-800">v{v.v}</span><span className="min-w-0 break-words">{v.change}</span>
                {v.v !== playbook.version && <button type="button" onClick={() => restore(v.v)} data-testid={`restore-v${v.v}`} className="rounded-full border border-slate-300 px-2.5 py-0.5 text-xs font-semibold hover:bg-slate-50">Go back to v{v.v}</button>}
              </li>
            ))}
          </ul>
        </details>
      )}
    </section>
  );
};
