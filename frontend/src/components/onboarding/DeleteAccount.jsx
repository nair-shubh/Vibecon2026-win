import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Loader2 } from "lucide-react";
import { toast } from "sonner";
import { api, errMsg } from "../../lib/api";
import { useAuth } from "../../context/AuthContext";
import { AlertDialog, AlertDialogContent, AlertDialogTitle, AlertDialogDescription, AlertDialogCancel } from "../ui/alert-dialog";

const WHAT = "This permanently deletes your business, card, files, customers, calls, recordings, bookings, practice and lessons.";
const KEEP = "We keep only one-way hashes of phone numbers that asked not to be called (no names), so they're never called again.";

export const DeleteAccount = () => {
  const { user, setUser } = useAuth();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const [typed, setTyped] = useState("");
  const [busy, setBusy] = useState(false);
  if (user?.is_demo) return null;

  const remove = async () => {
    setBusy(true);
    try {
      await api.delete("/account");
      setUser(null);
      navigate("/", { replace: true });
      toast.success("Your account was deleted.");
    } catch (e) {
      toast.error(errMsg(e, "We couldn't delete your account. Please try again."));
      setBusy(false);
    }
  };

  return (
    <section data-testid="delete-account-section" className="mx-auto mt-16 max-w-3xl border-t border-hairline pt-8">
      <h2 className="text-base font-medium text-ink">Delete account</h2>
      <p className="mt-1 text-sm text-body">Permanently remove your account and everything in it.</p>
      <button type="button" onClick={() => { setTyped(""); setOpen(true); }} data-testid="delete-account-button"
        className="mt-4 h-10 rounded-lg border border-red-300 px-4 text-sm font-medium text-red-700 transition-colors hover:bg-red-50">Delete account</button>
      <AlertDialog open={open} onOpenChange={(o) => !busy && setOpen(o)}>
        <AlertDialogContent data-testid="delete-account-dialog">
          <AlertDialogTitle>Delete your account?</AlertDialogTitle>
          <AlertDialogDescription asChild>
            <div className="space-y-2 text-sm text-body">
              <p data-testid="delete-account-what">{WHAT}</p>
              <p data-testid="delete-account-keep">{KEEP}</p>
            </div>
          </AlertDialogDescription>
          <label htmlFor="delete-confirm" className="mt-2 block text-sm text-ink">Type DELETE to confirm</label>
          <input id="delete-confirm" value={typed} onChange={(e) => setTyped(e.target.value)} autoComplete="off" data-testid="delete-account-input"
            className="h-10 w-full rounded-lg border border-hairline px-3 text-sm focus:outline-none focus:ring-2 focus:ring-red-200" />
          <div className="mt-2 flex justify-end gap-2">
            <AlertDialogCancel disabled={busy} data-testid="delete-account-cancel">Cancel</AlertDialogCancel>
            <button type="button" onClick={remove} disabled={typed !== "DELETE" || busy} data-testid="delete-account-confirm"
              className="inline-flex h-10 items-center gap-2 rounded-lg bg-red-600 px-4 text-sm font-medium text-white transition-opacity disabled:cursor-not-allowed disabled:opacity-40">
              {busy && <Loader2 className="h-4 w-4 animate-spin" />} Delete permanently
            </button>
          </div>
        </AlertDialogContent>
      </AlertDialog>
    </section>
  );
};
