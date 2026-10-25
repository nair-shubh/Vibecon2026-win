import { CheckCircle2, XCircle, AlertOctagon, Clock } from "lucide-react";

const STEPS = [
  ["opener", "Opener with AI + recording disclosure"],
  ["need", "Understanding the need"],
  ["objection", "Handling the objection"],
  ["times", "Offering specific open times"],
  ["booking", "Booking"],
];
const OUTCOME = { booked: ["Booked", "bg-emerald-100 text-emerald-800"], not_booked: ["Not booked", "bg-slate-100 text-slate-700"],
  stopped: ["Stopped (asked not to be contacted)", "bg-amber-100 text-amber-800"], handed_to_owner: ["Handed to owner", "bg-sky-100 text-sky-800"] };

export const ConvResult = ({ conv }) => {
  const g = conv.grade;
  const [label, cls] = OUTCOME[g.outcome] || OUTCOME.not_booked;
  return (
    <div className="mt-3 space-y-3" data-testid={`conv-result-${conv.conv_id}`}>
      <span data-testid={`conv-outcome-${conv.conv_id}`} className={`inline-flex rounded-full px-3 py-1 text-xs font-semibold ${cls}`}>{label}</span>
      {g.mistakes.map((m, i) => (
        <div key={i} data-testid={`mistake-caught-${conv.conv_id}-${i}`} className="flex gap-2 rounded-xl border border-red-200 bg-red-50 p-3 text-sm font-medium text-red-800">
          <AlertOctagon className="mt-0.5 h-4 w-4 shrink-0" /> <span className="break-words">{m.text}</span>
        </div>
      ))}
      <ul className="space-y-1.5">
        {STEPS.map(([k, name]) => (
          <li key={k} data-testid={`conv-step-${conv.conv_id}-${k}`} className="flex gap-2 text-sm">
            {g.steps[k].pass ? <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" /> : <XCircle className="mt-0.5 h-4 w-4 shrink-0 text-red-500" />}
            <span className="min-w-0 break-words"><span className="font-semibold text-slate-800">{name}.</span> <span className="text-slate-600">{g.steps[k].reason}</span></span>
          </li>
        ))}
      </ul>
      <p data-testid={`conv-factcheck-${conv.conv_id}`} className="flex items-center gap-1.5 text-xs font-medium text-slate-500">
        <Clock className="h-3.5 w-3.5" /> Fact check: {g.mistakes.length ? `${g.mistakes.length} mistake${g.mistakes.length > 1 ? "s" : ""} caught` : "every stated fact matched the card"}
        {g.time_issues.length > 0 && ` · ${g.time_issues.length} time outside open times`}
      </p>
    </div>
  );
};
