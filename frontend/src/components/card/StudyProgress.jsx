import { Check, Loader2, AlertTriangle, XCircle, BookOpenText } from "lucide-react";

const ICON = {
  running: <Loader2 className="h-4 w-4 animate-spin text-ink" />,
  done: <Check className="h-4 w-4 text-emerald-600" strokeWidth={3} />,
  warn: <AlertTriangle className="h-4 w-4 text-amber-600" />,
  error: <XCircle className="h-4 w-4 text-red-600" />,
};

export const ProgressLines = ({ lines }) => (
  <ul className="space-y-2">
    {lines.map((p) => (
      <li key={p.key} data-testid={`study-progress-line-${p.key}`} data-state={p.state} className="rise flex items-start gap-3 rounded-lg border border-hairline bg-white px-3 py-2.5">
        <span className="mt-0.5 shrink-0">{ICON[p.state]}</span>
        <span className="min-w-0 break-words text-sm text-ink">{p.text}</span>
      </li>
    ))}
  </ul>
);

export const StudyingView = ({ run, assistantName, restarting }) => (
  <section data-testid="studying-view" className="rise mx-auto max-w-2xl rounded-panel border border-hairline bg-white p-6 sm:p-10">
    <span className="flex h-11 w-11 items-center justify-center rounded-lg bg-ink text-white"><BookOpenText className="h-5 w-5" /></span>
    <h1 className="mt-5 break-words font-display text-2xl font-medium tracking-tight text-ink sm:text-3xl" data-testid="studying-title">
      {restarting ? `Restarting with ${restarting.website?.replace(/^https?:\/\//, "") || "your new details"}…` : `${assistantName} is studying your business`}
    </h1>
    <p className="mt-2 text-sm text-body sm:text-base">Reading your website and files. This usually takes about a minute. You can leave this page and come back.</p>
    <div className="mt-6" data-testid="study-progress">
      {!restarting && run?.progress?.length ? <ProgressLines lines={run.progress} /> : (
        <p className="flex items-center gap-2 text-sm text-body"><Loader2 className="h-4 w-4 animate-spin" /> Getting started…</p>
      )}
    </div>
  </section>
);

export const RunNotices = ({ run }) => {
  const lines = run?.status === "cancelled" ? [] : (run?.progress || []).filter((p) => p.state === "warn" || p.state === "error");
  if (!lines.length) return null;
  return <div data-testid="run-notices" className="mb-6"><ProgressLines lines={lines} /></div>;
};
