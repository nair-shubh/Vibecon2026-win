import { useState } from "react";
import { BadgeCheck, Loader2 } from "lucide-react";
import { api, errMsg } from "../../lib/api";

export const AccessCode = ({ onBusiness }) => {
  const [open, setOpen] = useState(false);
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState(null);
  const apply = async () => {
    setBusy(true);
    setMsg(null);
    try {
      const { data } = await api.post("/onboarding/access-code", { code });
      setMsg({ ok: true, text: data.message });
      onBusiness(data.business);
    } catch (e) {
      setMsg({ ok: false, text: errMsg(e, "That code didn't work") });
    } finally {
      setBusy(false);
    }
  };
  if (!open) return <button type="button" onClick={() => setOpen(true)} data-testid="access-code-link" className="mt-5 text-sm text-body underline-offset-4 hover:text-ink hover:underline">Have an access code?</button>;
  return (
    <div className="mt-5" data-testid="access-code-panel">
      {!msg?.ok && (
        <div className="flex max-w-md gap-2">
          <input value={code} onChange={(e) => setCode(e.target.value)} onKeyDown={(e) => e.key === "Enter" && code.trim() && apply()} placeholder="Access code" autoComplete="off"
            data-testid="access-code-input" className="h-11 flex-1 rounded-lg border border-hairline bg-white px-3 text-[15px] text-ink outline-none focus:border-ink" />
          <button type="button" onClick={apply} disabled={busy || !code.trim()} data-testid="access-code-apply-button" className="btn btn-outline h-11">
            {busy && <Loader2 className="h-4 w-4 animate-spin" />} Apply
          </button>
        </div>
      )}
      {msg && <p data-testid={msg.ok ? "access-code-success" : "access-code-error"} className={`mt-2 flex items-center gap-1.5 text-sm ${msg.ok ? "text-ink" : "text-red-700"}`}>{msg.ok && <BadgeCheck className="h-4 w-4" />}{msg.text}</p>}
    </div>
  );
};
