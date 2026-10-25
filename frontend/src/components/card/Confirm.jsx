import { Loader2 } from "lucide-react";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { api, errMsg } from "../../lib/api";

export const LooksRight = ({ card, onCard }) => {
  const [busy, setBusy] = useState(false);
  const navigate = useNavigate();
  const open = card.conflicts.length + card.please_confirm.length;
  if (card.confirmed_at)
    return (
      <div className="flex flex-col items-stretch gap-1 sm:items-end">
        <button type="button" onClick={() => navigate("/practice")} data-testid="go-to-practice-button" className="btn btn-primary">Start practice</button>
        <span data-testid="card-confirmed" className="text-xs text-body">Confirmed {new Date(card.confirmed_at).toLocaleString([], { dateStyle: "medium", timeStyle: "short" })}</span>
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
      <button type="button" onClick={confirm} disabled={!!open || busy} data-testid="looks-right-button" className="btn btn-primary">
        {busy && <Loader2 className="h-4 w-4 animate-spin" />} Looks right - start practice
      </button>
      {open > 0 && <span data-testid="looks-right-blocked" className="text-xs text-body">Resolve {open} items first</span>}
    </div>
  );
};
