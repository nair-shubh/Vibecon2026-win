import { HelpCircle, BadgeCheck, Loader2, ArrowRight } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { api, errMsg } from "../../lib/api";
import { InlineForm } from "./InlineForm";

export const PleaseConfirmPanel = ({ items, onCard }) => {
  if (!items.length) return null;
  const resolve = (id) => async (v) => {
    const { data } = await api.post(`/card/please-confirm/${id}/resolve`, { value: v.value.trim() });
    onCard(data.card);
  };
  return (
    <section data-testid="please-confirm-panel" className="rounded-2xl border border-sky-200 bg-sky-50/60 p-4 sm:p-5">
      <h2 className="flex items-center gap-2 font-display text-lg font-bold tracking-tight text-slate-900">
        <HelpCircle className="h-5 w-5" /> Please confirm <span className="text-sm font-medium text-slate-500">{items.length}</span>
      </h2>
      <ul className="mt-3 space-y-3">
        {items.map((p) => (
          <li key={p.pc_id} data-testid={`please-confirm-${p.pc_id}`} className="rounded-xl border border-sky-200 bg-white p-3">
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-500 break-words">{p.label}</p>
            <p className="mt-1 text-sm text-slate-700 break-words">{p.question}</p>
            {p.heard && <p className="mt-1 text-xs italic text-slate-500 break-words">I heard: "{p.heard}"</p>}
            <div className="mt-2">
              <InlineForm fields={[{ key: "value", placeholder: "The right answer", grow: true }]} onSave={resolve(p.pc_id)} testPrefix={`please-confirm-fill-${p.pc_id}`} />
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
};

export const LooksRight = ({ card, onCard }) => {
  const [busy, setBusy] = useState(false);
  const navigate = useNavigate();
  const open = card.conflicts.length + card.please_confirm.length;
  if (card.confirmed_at)
    return (
      <div className="flex flex-col items-stretch gap-2 sm:items-end">
        <span data-testid="card-confirmed" className="inline-flex h-11 items-center gap-2 rounded-full border border-emerald-200 bg-emerald-50 px-4 text-sm font-semibold text-emerald-700">
          <BadgeCheck className="h-4 w-4" /> Confirmed {new Date(card.confirmed_at).toLocaleString([], { dateStyle: "medium", timeStyle: "short" })}
        </span>
        <button type="button" onClick={() => navigate("/practice")} data-testid="go-to-practice-button"
          className="inline-flex h-10 items-center justify-center gap-2 rounded-full bg-slate-900 px-5 text-sm font-semibold text-white hover:bg-slate-800">
          Practice <ArrowRight className="h-4 w-4" />
        </button>
      </div>
    );
  const confirm = async () => {
    setBusy(true);
    try {
      const { data } = await api.post("/card/confirm");
      onCard(data.card);
      navigate("/practice");
    } catch (e) {
      toast.error(errMsg(e));
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="flex flex-col items-stretch gap-1 sm:items-end">
      <button type="button" onClick={confirm} disabled={!!open || busy} data-testid="looks-right-button"
        className="inline-flex h-11 items-center justify-center gap-2 whitespace-nowrap rounded-full bg-emerald-600 px-6 text-sm font-semibold text-white transition-colors hover:bg-emerald-700 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500">
        {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <BadgeCheck className="h-4 w-4" />} Looks right
      </button>
      {open > 0 && <span data-testid="looks-right-blocked" className="text-xs text-slate-500">Resolve {open} items first</span>}
    </div>
  );
};
