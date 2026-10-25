import { useEffect, useState } from "react";
import { PhoneIncoming } from "lucide-react";
import { toast } from "sonner";
import { api, errMsg } from "../../lib/api";

export const IncomingPanel = () => {
  const [s, setS] = useState(null);
  const [busy, setBusy] = useState(false);
  const load = () => api.get("/golive/incoming").then(({ data }) => setS(data)).catch(() => {});
  useEffect(() => { load(); }, []);
  const connect = () => {
    setBusy(true);
    api.post("/golive/incoming/connect").then(() => { toast.success("Incoming calls now come to this app"); load(); })
      .catch((e) => toast.error(errMsg(e))).finally(() => setBusy(false));
  };
  return (
    <section data-testid="incoming-panel" className="rounded-3xl border border-slate-200/80 bg-white p-5 sm:p-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h3 className="flex items-center gap-2 font-display text-lg font-bold text-slate-900"><PhoneIncoming className="h-4 w-4" /> Incoming calls</h3>
          <p className="mt-1 text-sm text-slate-600" data-testid="incoming-status">
            {s?.connected_here ? "Ava answers calls to your number and can book, move or cancel times." : "Incoming calls aren't connected to this app yet."}
          </p>
        </div>
        <button type="button" onClick={connect} disabled={busy || !s?.public_base_url_set} data-testid="incoming-connect-button"
          className="h-10 rounded-full bg-slate-900 px-5 text-sm font-semibold text-white hover:bg-slate-800 disabled:bg-slate-300">
          {s?.connected_here ? "Reconnect incoming calls" : "Connect incoming calls"}
        </button>
      </div>
      <p className="mt-3 text-xs text-slate-500" data-testid="incoming-small-print">All businesses share one number for now; a dedicated number per business is coming soon.</p>
    </section>
  );
};
