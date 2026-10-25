import { Loader2 } from "lucide-react";

export const Num = ({ label, value, testId }) => (
  <div className="min-w-[120px]">
    <p className="text-[32px] font-normal leading-none tracking-[-0.03em] text-ink" data-testid={testId}>{value}</p>
    <p className="mt-1 text-sm text-body">{label}</p>
  </div>
);

export const LiveCall = ({ p }) => (
  <section data-testid="golive-live-call" className="flex items-center gap-4 rounded-panel border border-ink bg-white p-6 sm:p-8">
    <Loader2 className="h-6 w-6 shrink-0 animate-spin text-ink" />
    <div className="min-w-0">
      <p className="text-2xl font-medium tracking-[-0.02em] text-ink">Calling {p.name.split(" ")[0]} now…</p>
      <p className="mt-1 text-sm text-body">{p.phone || "Ringing"} · you'll see the outcome here when it ends.</p>
    </div>
  </section>
);
