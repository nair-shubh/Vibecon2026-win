import { useState } from "react";
import { Pencil, Trash2, Plus, Loader2 } from "lucide-react";
import { toast } from "sonner";
import { api } from "../../lib/api";
import { SourceTag } from "./SourceTag";
import { InlineForm, SAVE_ERROR } from "./InlineForm";

const FACT_FIELDS = [
  { key: "label", placeholder: "What it is", autoFocus: true },
  { key: "value", placeholder: "Details", grow: true },
];

const FactRow = ({ fact, onCard }) => {
  const [editing, setEditing] = useState(false);
  const [deleting, setDeleting] = useState(false);

  const save = async (v) => {
    const { data } = await api.patch(`/card/facts/${fact.fact_id}`, { label: v.label.trim(), value: v.value.trim() });
    onCard(data.card);
    setEditing(false);
  };

  const remove = async () => {
    setDeleting(true);
    try {
      const { data } = await api.delete(`/card/facts/${fact.fact_id}`);
      onCard(data.card);
    } catch {
      toast.error(SAVE_ERROR);
      setDeleting(false);
    }
  };

  if (editing)
    return (
      <li data-testid={`fact-${fact.fact_id}`} className="rounded-xl border border-slate-300 bg-slate-50 p-3">
        <InlineForm fields={FACT_FIELDS} initial={fact} onSave={save} onCancel={() => setEditing(false)} testPrefix="fact-edit" />
      </li>
    );

  return (
    <li data-testid={`fact-${fact.fact_id}`} className="group rounded-xl border border-slate-200 bg-white p-3 transition-colors hover:border-slate-300">
      <div className="flex items-start gap-3">
        <div className="min-w-0 flex-1">
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-500 break-words">{fact.label}</p>
          <p data-testid={`fact-value-${fact.fact_id}`} className="mt-0.5 text-sm font-medium text-slate-900 break-words">{fact.value}</p>
          <div className="mt-2 flex flex-wrap items-center gap-2">
            <SourceTag fact={fact} testId={`fact-source-${fact.fact_id}`} />
          </div>
          {fact.evidence_quote && (
            <p data-testid={`fact-quote-${fact.fact_id}`} className="mt-2 border-l-2 border-slate-200 pl-2 text-xs italic leading-relaxed text-slate-500 break-words">
              "{fact.evidence_quote}"
            </p>
          )}
        </div>
        <div className="flex shrink-0 gap-1">
          <button type="button" onClick={() => setEditing(true)} data-testid={`fact-edit-${fact.fact_id}`} aria-label="Edit"
            className="rounded-lg p-2 text-slate-400 transition-colors hover:bg-slate-100 hover:text-slate-700"><Pencil className="h-4 w-4" /></button>
          <button type="button" onClick={remove} disabled={deleting} data-testid={`fact-delete-${fact.fact_id}`} aria-label="Delete"
            className="rounded-lg p-2 text-slate-400 transition-colors hover:bg-red-50 hover:text-red-600">
            {deleting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Trash2 className="h-4 w-4" />}
          </button>
        </div>
      </div>
    </li>
  );
};

export const CardSection = ({ section, facts, onCard }) => {
  const [adding, setAdding] = useState(false);
  const add = async (v) => {
    const { data } = await api.post("/card/facts", { section: section.id, label: v.label.trim(), value: v.value.trim() });
    onCard(data.card);
    setAdding(false);
  };
  return (
    <section data-testid={`card-section-${section.id}`} className="rounded-2xl border border-slate-200/80 bg-white p-4 shadow-[0_4px_16px_-6px_rgba(15,23,42,0.08)] sm:p-5">
      <div className="flex items-center justify-between gap-3">
        <h2 className="font-display text-lg font-bold tracking-tight text-slate-900">
          {section.label} <span className="ml-1 text-sm font-medium text-slate-400">{facts.length}</span>
        </h2>
        {!adding && (
          <button type="button" onClick={() => setAdding(true)} data-testid={`add-fact-${section.id}`}
            className="inline-flex items-center gap-1 rounded-full border border-slate-300 px-3 py-1 text-xs font-semibold text-slate-700 transition-colors hover:border-slate-500">
            <Plus className="h-3.5 w-3.5" /> Add
          </button>
        )}
      </div>
      {adding && <div className="mt-3"><InlineForm fields={FACT_FIELDS} onSave={add} onCancel={() => setAdding(false)} submitLabel="Add" testPrefix={`add-fact-${section.id}`} /></div>}
      {facts.length > 0 ? (
        <ul className="mt-3 space-y-2">{facts.map((f) => <FactRow key={f.fact_id} fact={f} onCard={onCard} />)}</ul>
      ) : (
        !adding && <p className="mt-2 text-sm text-slate-400">Nothing here yet.</p>
      )}
    </section>
  );
};
