import { useRef, useState } from "react";
import { Upload, ClipboardPaste, UserPlus } from "lucide-react";
import { toast } from "sonner";
import { api, errMsg } from "../../lib/api";

const report = (data) => {
  const bad = data.invalid?.length ? ` ${data.invalid.length} row${data.invalid.length > 1 ? "s" : ""} skipped (phone number isn't valid).` : "";
  toast.success(`Added ${data.added}${data.duplicates ? `, ${data.duplicates} already on the list` : ""}.${bad}`);
};

export const AddPeople = ({ onDone, assistantName }) => {
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const file = useRef(null);
  const run = async (fn) => {
    setBusy(true);
    try { const { data } = await fn(); report(data); onDone(); return true; } catch (e) { toast.error(errMsg(e)); return false; } finally { setBusy(false); }
  };
  const upload = (e) => {
    const f = e.target.files?.[0];
    if (!f) return;
    const fd = new FormData();
    fd.append("file", f);
    run(() => api.post("/golive/people/import", fd)).finally(() => { e.target.value = ""; });
  };
  const btn = "inline-flex h-10 items-center gap-2 rounded-full border border-slate-300 bg-white px-4 text-sm font-semibold text-slate-800 hover:bg-slate-50 disabled:opacity-50";
  return (
    <section data-testid="add-people" className="rounded-3xl border border-slate-200/80 bg-white p-5 sm:p-6">
      <h3 className="font-display text-lg font-bold text-slate-900">Who should {assistantName} call?</h3>
      <p className="mt-1 text-sm text-slate-500">Name, phone, and a short note (like "asked for a quote Tuesday"). Nobody is called until you tick that they agreed.</p>
      <div className="mt-4 flex flex-wrap gap-2">
        <input ref={file} type="file" accept=".csv,text/csv" className="hidden" onChange={upload} data-testid="people-csv-input" />
        <button type="button" className={btn} disabled={busy} onClick={() => file.current?.click()} data-testid="people-csv-button"><Upload className="h-4 w-4" /> Upload CSV</button>
        <button type="button" className={btn} disabled={busy} onClick={() => run(() => api.post("/golive/people/me"))} data-testid="add-me-button"><UserPlus className="h-4 w-4" /> Add me as a test customer</button>
      </div>
      <textarea value={text} onChange={(e) => setText(e.target.value)} rows={3} data-testid="people-paste-input"
        placeholder={"Jordan Lee, (415) 555-2671, asked for a quote Tuesday"} className="mt-4 w-full rounded-xl border border-slate-300 p-3 text-sm focus:border-teal-600 focus:outline-none" />
      <button type="button" className={`${btn} mt-2`} disabled={busy || !text.trim()} data-testid="people-paste-button"
        onClick={async () => { if (await run(() => api.post("/golive/people/paste", { text }))) setText(""); }}><ClipboardPaste className="h-4 w-4" /> Add pasted rows</button>
    </section>
  );
};
