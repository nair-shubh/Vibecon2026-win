import { useState } from "react";
import { Scale, CircleDashed, Loader2 } from "lucide-react";
import { api } from "../../lib/api";
import { SourceTag, sourceName } from "./SourceTag";
import { InlineForm, SaveError } from "./InlineForm";

const Conflict = ({ c, onCard }) => {
  const [picking, setPicking] = useState(null);
  const [failed, setFailed] = useState(false);
  const pick = async (optionId) => {
    setPicking(optionId);
    setFailed(false);
    try {
      const { data } = await api.post(`/card/conflicts/${c.conflict_id}/resolve`, { option_id: optionId });
      onCard(data.card);
    } catch {
      setFailed(true);
      setPicking(null);
    }
  };
  const custom = async (v) => {
    const { data } = await api.post(`/card/conflicts/${c.conflict_id}/resolve`, { value: v.value.trim() });
    onCard(data.card);
  };
  const summary = c.options.map((o) => `${sourceName(o)} says ${o.value}`).join(", ");
  return (
    <li data-testid={`conflict-${c.conflict_id}`} className="rounded-xl border border-amber-200 bg-white p-3">
      <p className="text-xs font-semibold uppercase tracking-wide text-slate-500 break-words">{c.label}</p>
      <p data-testid={`conflict-summary-${c.conflict_id}`} className="mt-1 text-sm text-slate-700 break-words">{summary}</p>
      <ul className="mt-3 space-y-2">
        {c.options.map((o) => (
          <li key={o.option_id} className="flex items-start gap-2 rounded-lg bg-slate-50 p-2">
            <div className="min-w-0 flex-1">
              <p className="text-sm font-medium text-slate-900 break-words">{o.value}</p>
              <div className="mt-1"><SourceTag fact={o} testId={`conflict-option-source-${o.option_id}`} /></div>
            </div>
            <button type="button" onClick={() => pick(o.option_id)} disabled={!!picking} data-testid={`conflict-pick-${o.option_id}`}
              className="inline-flex shrink-0 items-center gap-1 rounded-full bg-slate-900 px-3 py-1 text-xs font-semibold text-white transition-colors hover:bg-slate-700">
              {picking === o.option_id && <Loader2 className="h-3 w-3 animate-spin" />} Use this
            </button>
          </li>
        ))}
      </ul>
      <SaveError show={failed} testId={`conflict-error-${c.conflict_id}`} />
      <p className="mb-1.5 mt-3 text-xs text-slate-500">Or type the right value:</p>
      <InlineForm fields={[{ key: "value", placeholder: "Correct value", grow: true }]} onSave={custom} submitLabel="Save" testPrefix={`conflict-custom-${c.conflict_id}`} />
    </li>
  );
};

const MissingItem = ({ m, onCard }) => {
  const [open, setOpen] = useState(false);
  const fill = async (v) => {
    const { data } = await api.post(`/card/missing/${m.missing_id}/fill`, { value: v.value.trim() });
    onCard(data.card);
  };
  return (
    <li data-testid={`missing-${m.missing_id}`} className="rounded-xl border border-slate-200 bg-white p-3">
      <div className="flex items-center justify-between gap-2">
        <p className="text-sm text-slate-700 break-words">{m.text}</p>
        {!open && (
          <button type="button" onClick={() => setOpen(true)} data-testid={`missing-add-${m.missing_id}`}
            className="shrink-0 rounded-full border border-slate-300 px-3 py-1 text-xs font-semibold text-slate-700 hover:border-slate-500">Add</button>
        )}
      </div>
      {open && <div className="mt-2"><InlineForm fields={[{ key: "value", placeholder: m.label, grow: true, autoFocus: true }]} onSave={fill} onCancel={() => setOpen(false)} testPrefix={`missing-fill-${m.missing_id}`} /></div>}
    </li>
  );
};

const Panel = ({ testId, icon: Icon, tone, title, count, children }) => (
  <section data-testid={testId} className={`rounded-2xl border p-4 sm:p-5 ${tone}`}>
    <h2 className="flex items-center gap-2 font-display text-lg font-bold tracking-tight text-slate-900">
      <Icon className="h-5 w-5" /> {title} <span className="text-sm font-medium text-slate-500">{count}</span>
    </h2>
    {children}
  </section>
);

export const ConflictsPanel = ({ conflicts, onCard }) => (
  <Panel testId="conflicts-panel" icon={Scale} tone="border-amber-200 bg-amber-50/60" title="Conflicts" count={conflicts.length}>
    {conflicts.length ? <ul className="mt-3 space-y-3">{conflicts.map((c) => <Conflict key={c.conflict_id} c={c} onCard={onCard} />)}</ul>
      : <p className="mt-2 text-sm text-slate-500">Your sources agree with each other.</p>}
  </Panel>
);

export const MissingPanel = ({ missing, onCard }) => (
  <Panel testId="missing-panel" icon={CircleDashed} tone="border-slate-200 bg-slate-50" title="Missing" count={missing.length}>
    {missing.length ? <ul className="mt-3 space-y-2">{missing.map((m) => <MissingItem key={m.missing_id} m={m} onCard={onCard} />)}</ul>
      : <p className="mt-2 text-sm text-slate-500">Nothing important is missing.</p>}
  </Panel>
);
