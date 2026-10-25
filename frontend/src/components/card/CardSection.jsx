import { useState } from "react";
import { Pencil, Trash2, Loader2 } from "lucide-react";
import { toast } from "sonner";
import { api } from "../../lib/api";
import { SourceTag, sourceDetail } from "./SourceTag";
import { InlineForm, SAVE_ERROR } from "./InlineForm";

const FACT_FIELDS = [
  { key: "label", placeholder: "What it is", autoFocus: true },
  { key: "value", placeholder: "Details", grow: true },
];

export const GROUPS = [
  ["Services", ["services"]], ["Prices", ["prices", "fees"]], ["Hours", ["hours"]], ["Service area", ["service_area"]],
  ["Policies", ["warranty", "contact", "tone", "other"]], ["FAQs", ["faqs"]],
];

const FactRow = ({ fact, onCard }) => {
  const [editing, setEditing] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [quote, setQuote] = useState(false);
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
    return <li data-testid={`fact-${fact.fact_id}`} className="py-3"><InlineForm fields={FACT_FIELDS} initial={fact} onSave={save} onCancel={() => setEditing(false)} testPrefix="fact-edit" /></li>;
  const detail = sourceDetail(fact);
  return (
    <li data-testid={`fact-${fact.fact_id}`} className="group grid grid-cols-1 gap-1 py-3 sm:grid-cols-12 sm:gap-4">
      <p className="break-words text-sm text-body sm:col-span-4">{fact.label}</p>
      <div className="min-w-0 sm:col-span-8">
        <div className="flex items-start gap-3">
          <p data-testid={`fact-value-${fact.fact_id}`} className="min-w-0 flex-1 break-words text-[15px] text-ink">{fact.value}</p>
          <div className="flex shrink-0 gap-0.5 opacity-100 transition-opacity sm:opacity-0 sm:group-hover:opacity-100 sm:focus-within:opacity-100">
            <button type="button" onClick={() => setEditing(true)} data-testid={`fact-edit-${fact.fact_id}`} aria-label="Edit" className="rounded-md p-1.5 text-quiet hover:bg-soft hover:text-ink"><Pencil className="h-3.5 w-3.5" /></button>
            <button type="button" onClick={remove} disabled={deleting} data-testid={`fact-delete-${fact.fact_id}`} aria-label="Delete" className="rounded-md p-1.5 text-quiet hover:bg-red-50 hover:text-red-600">
              {deleting ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Trash2 className="h-3.5 w-3.5" />}
            </button>
          </div>
        </div>
        <div className="mt-1 flex flex-wrap items-center gap-3">
          <SourceTag fact={fact} testId={`fact-source-${fact.fact_id}`} />
          {(fact.evidence_quote || detail) && (
            <button type="button" onClick={() => setQuote((q) => !q)} data-testid={`fact-details-${fact.fact_id}`} className="text-xs text-quiet hover:text-ink">{quote ? "Hide details" : "Show details"}</button>
          )}
        </div>
        {quote && (
          <div className="mt-2 space-y-1 border-l border-hairline pl-3 text-xs leading-relaxed text-body">
            {detail && <p className="break-words">{detail}</p>}
            {fact.evidence_quote && <p data-testid={`fact-quote-${fact.fact_id}`} className="break-words italic">"{fact.evidence_quote}"</p>}
          </div>
        )}
      </div>
    </li>
  );
};

const AddFact = ({ section, onCard, multi }) => {
  const [adding, setAdding] = useState(false);
  const add = async (v) => {
    const { data } = await api.post("/card/facts", { section: section.id, label: v.label.trim(), value: v.value.trim() });
    onCard(data.card);
    setAdding(false);
  };
  if (adding) return <div className="w-full pt-2"><InlineForm fields={FACT_FIELDS} onSave={add} onCancel={() => setAdding(false)} submitLabel="Add" testPrefix={`add-fact-${section.id}`} /></div>;
  return <button type="button" onClick={() => setAdding(true)} data-testid={`add-fact-${section.id}`} className="text-sm text-body hover:text-ink">+ Add{multi ? ` ${section.label.toLowerCase()}` : ""}</button>;
};

export const CardTiles = ({ groups, onCard }) => {
  const [open, setOpen] = useState(null);
  const shown = groups.find(([t]) => t === open);
  return (
    <section data-testid="card-facts">
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
        {groups.map(([title, parts]) => {
          const n = parts.reduce((s, p) => s + p.facts.length, 0);
          return (
            <button key={title} type="button" onClick={() => setOpen(open === title ? null : title)} data-testid={`card-tile-${title.toLowerCase().replace(" ", "-")}`}
              className={`rounded-panel border p-4 text-left transition-colors ${open === title ? "border-ink" : "border-hairline hover:bg-soft"}`}>
              <p className="text-sm text-body">{title}</p>
              <p className="mt-1 text-[28px] font-normal leading-none tracking-[-0.03em] text-ink">{n}</p>
            </button>
          );
        })}
      </div>
      {shown && <div className="mt-4 rounded-panel border border-hairline bg-white p-5 sm:p-6"><CardGroup title={shown[0]} parts={shown[1]} onCard={onCard} /></div>}
    </section>
  );
};

export const CardGroup = ({ title, parts, onCard }) => {
  const facts = parts.flatMap((p) => p.facts);
  return (
    <section data-testid={`card-group-${title.toLowerCase().replace(" ", "-")}`} className="border-t border-hairline pt-5 first:border-t-0 first:pt-0">
      <div className="flex items-baseline justify-between gap-3">
        <h2 className="text-lg font-medium tracking-[-0.01em] text-ink">{title}</h2>
        <span className="eyebrow text-quiet">{facts.length}</span>
      </div>
      {parts.map(({ section, facts: fs }) => (
        <div key={section.id} data-testid={`card-section-${section.id}`}>
          {parts.length > 1 && fs.length > 0 && <p className="eyebrow mt-4 text-quiet">{section.label}</p>}
          {fs.length > 0 && <ul className="divide-y divide-hairline">{fs.map((f) => <FactRow key={f.fact_id} fact={f} onCard={onCard} />)}</ul>}
        </div>
      ))}
      {!facts.length && <p className="mt-2 text-sm text-quiet">Nothing here yet.</p>}
      <div className="mt-2 flex flex-wrap gap-x-5 gap-y-1">{parts.map(({ section }) => <AddFact key={section.id} section={section} onCard={onCard} multi={parts.length > 1} />)}</div>
    </section>
  );
};
