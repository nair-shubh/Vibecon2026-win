import { useState } from "react";
import { Loader2 } from "lucide-react";
import { api } from "../../lib/api";
import { sourceName } from "./SourceTag";
import { InlineForm, SaveError } from "./InlineForm";

const ONE = [{ key: "value", placeholder: "Your answer", grow: true, autoFocus: true }];

const useAct = (onCard) => {
  const [busy, setBusy] = useState(null);
  const [failed, setFailed] = useState(false);
  const run = async (key, path, body) => {
    setBusy(key);
    setFailed(false);
    try {
      const { data } = await api.post(path, body);
      onCard(data.card);
    } catch {
      setFailed(true);
      setBusy(null);
    }
  };
  return { busy, failed, run };
};

const Quiet = ({ onClick, testId, children, busy }) => (
  <button type="button" onClick={onClick} data-testid={testId} disabled={busy}
    className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-hairline px-3 text-sm text-ink hover:bg-soft disabled:opacity-50">
    {busy && <Loader2 className="h-3.5 w-3.5 animate-spin" />}{children}
  </button>
);

const Confirm = ({ p, onCard }) => {
  const [editing, setEditing] = useState(!p.heard);
  const a = useAct(onCard);
  const path = `/card/please-confirm/${p.pc_id}/resolve`;
  return (
    <li data-testid={`please-confirm-${p.pc_id}`} className="py-4">
      <p className="text-[15px] text-ink">{p.question || p.label}</p>
      {p.heard && <p className="mt-1 text-sm text-body">Ava heard: <span className="text-ink">{p.heard}</span></p>}
      {editing ? (
        <div className="mt-3"><InlineForm fields={ONE} onSave={(v) => api.post(path, { value: v.value.trim() }).then(({ data }) => onCard(data.card))} onCancel={p.heard ? () => setEditing(false) : undefined} testPrefix={`please-confirm-fill-${p.pc_id}`} /></div>
      ) : (
        <div className="mt-3 flex flex-wrap gap-2">
          <Quiet onClick={() => a.run("use", path, { value: p.heard })} busy={a.busy === "use"} testId={`please-confirm-use-${p.pc_id}`}>Use this answer</Quiet>
          <button type="button" onClick={() => setEditing(true)} data-testid={`please-confirm-edit-${p.pc_id}`} className="px-2 text-sm text-body hover:text-ink">Edit</button>
        </div>
      )}
      <SaveError show={a.failed} testId={`please-confirm-error-${p.pc_id}`} />
    </li>
  );
};

const Conflict = ({ c, onCard }) => {
  const [editing, setEditing] = useState(false);
  const a = useAct(onCard);
  const path = `/card/conflicts/${c.conflict_id}/resolve`;
  return (
    <li data-testid={`conflict-${c.conflict_id}`} className="py-4">
      <p className="text-[15px] text-ink">Which {c.label.toLowerCase()} is right?</p>
      <div className="mt-3 flex flex-col gap-2">
        {c.options.map((o) => (
          <button key={o.option_id} type="button" onClick={() => a.run(o.option_id, path, { option_id: o.option_id })} disabled={!!a.busy} data-testid={`conflict-pick-${o.option_id}`}
            className="flex items-start justify-between gap-3 rounded-lg border border-hairline px-3 py-2 text-left hover:border-ink">
            <span className="min-w-0 break-words text-sm text-ink">{o.value}</span>
            <span className="eyebrow shrink-0 pt-0.5 text-[11px] text-quiet">{a.busy === o.option_id ? "Saving" : sourceName(o).split(" (")[0]}</span>
          </button>
        ))}
      </div>
      {editing ? <div className="mt-3"><InlineForm fields={ONE} onSave={(v) => api.post(path, { value: v.value.trim() }).then(({ data }) => onCard(data.card))} onCancel={() => setEditing(false)} testPrefix={`conflict-custom-${c.conflict_id}`} /></div>
        : <button type="button" onClick={() => setEditing(true)} data-testid={`conflict-edit-${c.conflict_id}`} className="mt-2 text-sm text-body hover:text-ink">Edit</button>}
      <SaveError show={a.failed} testId={`conflict-error-${c.conflict_id}`} />
    </li>
  );
};

const Missing = ({ m, onCard }) => (
  <li data-testid={`missing-${m.missing_id}`} className="py-4">
    <p className="text-[15px] text-ink">{m.text}</p>
    <div className="mt-3">
      <InlineForm fields={[{ key: "value", placeholder: m.label, grow: true }]} onSave={(v) => api.post(`/card/missing/${m.missing_id}/fill`, { value: v.value.trim() }).then(({ data }) => onCard(data.card))} testPrefix={`missing-fill-${m.missing_id}`} />
    </div>
  </li>
);

export const NeedsAnswer = ({ card, onCard }) => {
  const pcs = card.please_confirm || [];
  const n = pcs.length + card.conflicts.length + card.missing.length;
  return (
    <section id="needs-answer" data-testid="needs-answer-panel" className="scroll-mt-6 rounded-panel border border-hairline bg-white p-5">
      <div className="flex items-baseline justify-between">
        <h2 className="text-lg font-medium tracking-[-0.01em] text-ink">Needs your answer</h2>
        <span className="eyebrow text-quiet" data-testid="needs-answer-count">{n}</span>
      </div>
      {n === 0 ? <p className="mt-2 text-sm text-body" data-testid="needs-answer-empty">Nothing open. Your card is complete.</p> : (
        <ul className="divide-y divide-hairline">
          {card.conflicts.map((c) => <Conflict key={c.conflict_id} c={c} onCard={onCard} />)}
          {pcs.map((p) => <Confirm key={p.pc_id} p={p} onCard={onCard} />)}
          {card.missing.map((m) => <Missing key={m.missing_id} m={m} onCard={onCard} />)}
        </ul>
      )}
    </section>
  );
};
