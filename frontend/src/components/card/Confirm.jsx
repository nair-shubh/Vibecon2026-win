import { Loader2 } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { api, errMsg } from "../../lib/api";

export const NEEDS_ANSWER_ID = "needs-answer";

export const pulse = () => {
  const el = document.getElementById(NEEDS_ANSWER_ID);
  if (!el) return;
  el.scrollIntoView({ behavior: "smooth", block: "start" });
  el.classList.remove("pulse-ink");
  void el.offsetWidth; // restart the animation on repeat clicks
  el.classList.add("pulse-ink");
};

export const LooksRight = ({ card, onCard, onDone, label = "Looks right - start practice", primary = true }) => {
  const [busy, setBusy] = useState(false);
  const [hint, setHint] = useState(false);
  const navigate = useNavigate();
  const open = card.conflicts.length + card.please_confirm.length;
  const click = async () => {
    if (open) {
      setHint(true);
      pulse();
      return;
    }
    setBusy(true);
    try {
      const { data } = await api.post("/card/confirm");
      onCard(data.card);
      onDone?.();
      navigate("/practice");
    } catch (e) {
      toast.error(errMsg(e));
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="flex flex-col items-stretch gap-1 sm:items-end">
      <button type="button" onClick={click} disabled={busy} data-testid="looks-right-button" className={`btn btn-lg ${primary ? "btn-primary" : "btn-outline"}`}>
        {busy && <Loader2 className="h-4 w-4 animate-spin" />} {label}
      </button>
      {open > 0 && hint && <span data-testid="looks-right-blocked" className="text-sm text-ink">Answer {open} item{open === 1 ? "" : "s"} to continue</span>}
    </div>
  );
};
