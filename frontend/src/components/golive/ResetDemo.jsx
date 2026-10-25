import { RotateCcw } from "lucide-react";
import { toast } from "sonner";
import { api, errMsg } from "../../lib/api";
import { AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger } from "../ui/alert-dialog";

export const ResetDemo = ({ onDone }) => {
  const reset = () => api.post("/demo/reset").then(() => { toast.success("Demo reset"); onDone(); }).catch((e) => toast.error(errMsg(e)));
  return (
    <AlertDialog>
      <AlertDialogTrigger asChild>
        <button type="button" data-testid="reset-demo-button" className="inline-flex h-10 items-center gap-2 rounded-full border border-slate-300 px-4 text-sm font-semibold text-slate-700 hover:bg-slate-50">
          <RotateCcw className="h-4 w-4" /> Reset demo
        </button>
      </AlertDialogTrigger>
      <AlertDialogContent data-testid="reset-demo-dialog">
        <AlertDialogHeader>
          <AlertDialogTitle>Reset the demo?</AlertDialogTitle>
          <AlertDialogDescription>This clears judge-added customers, calls and bookings.</AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel data-testid="reset-demo-cancel">Cancel</AlertDialogCancel>
          <AlertDialogAction onClick={reset} data-testid="reset-demo-confirm">Reset</AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
};
