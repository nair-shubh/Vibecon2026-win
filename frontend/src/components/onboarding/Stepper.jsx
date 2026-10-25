import { Check } from "lucide-react";

export const STEPS = ["Your business", "Files", "Customers", "Voice & name", "Plan"];

export const Stepper = ({ step, furthest, completed, onGo }) => (
  <nav data-testid="onboarding-stepper" className="mb-6">
    <div className="mb-3 flex items-center justify-between sm:hidden">
      <p data-testid="stepper-mobile-label" className="text-sm font-semibold text-ink">
        Step {step} of {STEPS.length}: {STEPS[step - 1]}
      </p>
    </div>
    <div className="h-1.5 overflow-hidden rounded-full bg-hairline sm:hidden">
      <div className="h-full rounded-lg bg-ink transition-[width] duration-300" style={{ width: `${(step / STEPS.length) * 100}%` }} />
    </div>
    <ol className="hidden items-center gap-2 sm:flex">
      {STEPS.map((label, i) => {
        const n = i + 1;
        const reachable = completed || n <= furthest;
        const done = completed || n < furthest;
        const active = n === step;
        return (
          <li key={label} className="flex flex-1 items-center gap-2">
            <button
              type="button"
              data-testid={`stepper-step-${n}`}
              disabled={!reachable}
              onClick={() => onGo(n)}
              className={`flex w-full items-center gap-2 rounded-full border px-3 py-2 text-left text-sm font-medium transition-colors duration-150 ${
                active ? "border-slate-900 bg-ink text-white" : reachable ? "border-hairline bg-white text-body hover:border-slate-400" : "border-hairline bg-soft text-quiet"
              }`}
            >
              <span className={`flex h-5 w-5 shrink-0 items-center justify-center rounded-full text-[11px] font-bold ${
                active ? "bg-white text-ink" : done ? "bg-ink text-white" : "bg-hairline text-body"}`}>
                {done && !active ? <Check className="h-3 w-3" strokeWidth={3} /> : n}
              </span>
              <span className="truncate">{label}</span>
            </button>
          </li>
        );
      })}
    </ol>
  </nav>
);
