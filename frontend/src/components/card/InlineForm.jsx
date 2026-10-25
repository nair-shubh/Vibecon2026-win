import { useState } from "react";
import { Loader2, AlertCircle } from "lucide-react";
import { Input } from "../ui/input";
import { Button } from "../ui/button";

export const SAVE_ERROR = "Couldn't save. Try again.";

export const SaveError = ({ show, testId }) =>
  show ? (
    <p data-testid={testId} className="mt-1.5 flex items-center gap-1 text-xs font-medium text-red-600">
      <AlertCircle className="h-3.5 w-3.5" /> {SAVE_ERROR}
    </p>
  ) : null;

// Inline form whose text is kept when the save fails.
export const InlineForm = ({ fields, initial = {}, onSave, onCancel, submitLabel = "Save", testPrefix }) => {
  const [values, setValues] = useState(() => Object.fromEntries(fields.map((f) => [f.key, initial[f.key] || ""])));
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  const ready = fields.every((f) => values[f.key].trim());

  const submit = async (e) => {
    e.preventDefault();
    if (!ready) return;
    setBusy(true);
    setFailed(false);
    try {
      await onSave(values);
    } catch {
      setFailed(true);
      setBusy(false);
    }
  };

  return (
    <form onSubmit={submit} className="space-y-2" data-testid={`${testPrefix}-form`}>
      <div className="flex flex-col gap-2 sm:flex-row">
        {fields.map((f) => (
          <Input key={f.key} value={values[f.key]} placeholder={f.placeholder} aria-label={f.placeholder} autoFocus={f.autoFocus}
            data-testid={`${testPrefix}-${f.key}-input`} onChange={(e) => setValues((v) => ({ ...v, [f.key]: e.target.value }))}
            className={`h-10 rounded-lg border-slate-300 bg-white text-sm ${f.grow ? "sm:flex-[2]" : "sm:flex-1"}`} />
        ))}
      </div>
      <div className="flex items-center gap-2">
        <Button type="submit" size="sm" disabled={!ready || busy} data-testid={`${testPrefix}-save`} className="rounded-full bg-slate-900 px-4 text-white hover:bg-slate-800">
          {busy && <Loader2 className="mr-1.5 h-3.5 w-3.5 animate-spin" />}{submitLabel}
        </Button>
        {onCancel && <Button type="button" size="sm" variant="ghost" onClick={onCancel} data-testid={`${testPrefix}-cancel`} className="rounded-full">Cancel</Button>}
      </div>
      <SaveError show={failed} testId={`${testPrefix}-error`} />
    </form>
  );
};
