import { useState } from "react";
import { Loader2 } from "lucide-react";
import { api } from "../../lib/api";
import { sourceName } from "./SourceTag";
import { InlineForm, SaveError } from "./InlineForm";

export const NEEDS_ANSWER_ID = "needs-answer";

// The same list, in the same order, as the teaching call and "Type it instead" (server: /calls/questions).
const itemsOf = (card, questions) => (questions || []).map((q) => {
  if (q.kind === "conflict") { const c = card.conflicts.find((x) => x.conflict_id === q.ref_id); return c && { kind: "conflict", id: c.conflict_id, c }; }
  if (q.kind === "confirm") { const p = (card.please_confirm || []).find((x) => x.pc_id === q.ref_id); return p && { kind: "confirm", id: p.pc_id, p }; }
  if (q.kind === "missing") { const m = card.missing.find((x) => x.missing_id === q.ref_id); return m && { kind: "missing", id: m.missing_id, m }; }
  return { kind: "typed", id: q.qid, q };
}).filter(Boolean);

const question = (it) => (it.kind === "conflict" ? `Which ${it.c.label.toLowerCase()} is right?` : it.kind === "confirm" ? it.p.question || it.p.label
  : it.kind === "typed" ? it.q.text : it.m.text);

// "Ava heard" is only offered as an answer when it actually is one.
const NOT_AN_ANSWER = /\b(said nothing|didn'?t (say|answer|mention|know)|did not|no answer|not sure|unclear|nothing about|not mentioned|skipped|no clear)\b/i;

const Body = ({ it, onCard }) => {
  const [typing, setTyping] = useState(false);
  const [busy, setBusy] = useState(null);
  const [failed, setFailed] = useState(false);
  const post = async (key, path, body) => {
    setBusy(key);
    setFailed(false);
    try { const { data } = await api.post(path, body); onCard(data.card); } catch { setFailed(true); setBusy(null); }
  };
  const save = (path) => (v) => api.post(path, { value: v.value.trim() }).then(({ data }) => onCard(data.card));
  if (it.kind === "conflict") {
    const path = `/card/conflicts/${it.id}/resolve`;
    return (
      <>
        <div className="mt-5 grid gap-3 sm:grid-cols-2">
          {it.c.options.map((o) => (
            <button key={o.option_id} type="button" disabled={!!busy} onClick={() => post(o.option_id, path, { option_id: o.option_id })} data-testid={`conflict-pick-${o.option_id}`}
              className="flex min-h-[72px] flex-col items-start justify-center rounded-lg border border-hairline px-4 py-3 text-left hover:border-ink">
              <span className="break-words text-lg text-ink">{busy === o.option_id ? "Saving…" : o.value}</span>
              <span className="eyebrow mt-1 text-[11px] text-quiet">{sourceName(o).split(" (")[0]}</span>
            </button>
          ))}
        </div>
        {typing ? <div className="mt-4"><InlineForm fields={[{ key: "value", placeholder: "Your answer", grow: true, autoFocus: true }]} onSave={save(path)} onCancel={() => setTyping(false)} testPrefix={`conflict-custom-${it.id}`} /></div>
          : <button type="button" onClick={() => setTyping(true)} data-testid={`conflict-edit-${it.id}`} className="mt-4 text-sm text-body hover:text-ink">Type my own</button>}
        <SaveError show={failed} testId={`conflict-error-${it.id}`} />
      </>
    );
  }
  if (it.kind === "typed") {
    const saveTyped = (v) => api.post("/calls/typed", { answers: [{ qid: it.q.qid, text: v.value.trim() }] }).then(({ data }) => onCard(data.card));
    return <div className="mt-5"><InlineForm fields={[{ key: "value", placeholder: "Your answer", grow: true }]} onSave={saveTyped} testPrefix={`typed-fill-${it.id}`} /></div>;
  }
  const path = it.kind === "confirm" ? `/card/please-confirm/${it.id}/resolve` : `/card/missing/${it.id}/fill`;
  const heard = it.kind === "confirm" && it.p.heard && !NOT_AN_ANSWER.test(it.p.heard) ? it.p.heard : null;
  return (
    <>
      {heard && <p className="mt-3 text-lg text-body">Ava heard: <span className="text-ink" data-testid={`heard-${it.id}`}>{heard}</span></p>}
      {heard && !typing && (
        <div className="mt-5 flex flex-wrap gap-3">
          <button type="button" onClick={() => post("use", path, { value: heard })} disabled={!!busy} data-testid={`please-confirm-use-${it.id}`} className="btn btn-primary">
            {busy === "use" && <Loader2 className="h-4 w-4 animate-spin" />} Use this answer
          </button>
          <button type="button" onClick={() => setTyping(true)} data-testid={`please-confirm-edit-${it.id}`} className="btn btn-outline">Type my own</button>
        </div>
      )}
      {(!heard || typing) && (
        <div className="mt-5"><InlineForm fields={[{ key: "value", placeholder: it.kind === "missing" ? it.m.label : "Your answer", grow: true, autoFocus: !!heard }]}
          onSave={save(path)} onCancel={heard ? () => setTyping(false) : undefined} testPrefix={`${it.kind === "missing" ? "missing" : "please-confirm"}-fill-${it.id}`} /></div>
      )}
      <SaveError show={failed} testId={`answer-error-${it.id}`} />
    </>
  );
};

export const NeedsAnswer = ({ card, questions, more = 0, onCard }) => {
  const items = itemsOf(card, questions);
  const [i, setI] = useState(0);
  const at = items.length ? Math.min(i, items.length - 1) : 0;
  const it = items[at];
  return (
    <section id={NEEDS_ANSWER_ID} data-testid="needs-answer-panel" className="scroll-mt-6 rounded-panel border border-hairline bg-white p-6 sm:p-8">
      {!questions ? <p className="flex items-center gap-2 text-lg text-body"><Loader2 className="h-4 w-4 animate-spin" /> Loading questions…</p>
        : !it ? <p className="text-lg text-body" data-testid="needs-answer-empty">No questions left. Your card is complete.</p> : (
        <div key={it.id} data-testid={`${it.kind === "conflict" ? "conflict" : it.kind === "confirm" ? "please-confirm" : it.kind === "typed" ? "typed" : "missing"}-${it.id}`}>
          <div className="flex items-center justify-between gap-3">
            <p className="eyebrow text-quiet" data-testid="needs-answer-count">Question {at + 1} of {items.length}{more > 0 ? ` · ${more} more after these` : ""}</p>
            {items.length > 1 && <button type="button" onClick={() => setI((at + 1) % items.length)} data-testid="question-skip" className="text-sm text-body hover:text-ink">Skip</button>}
          </div>
          <p className="mt-3 break-words text-[22px] leading-snug text-ink" data-testid="question-text">{question(it)}</p>
          <Body it={it} onCard={onCard} />
        </div>
      )}
    </section>
  );
};
