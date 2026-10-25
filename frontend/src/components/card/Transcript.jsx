export const Transcript = ({ lines, testId }) => (
  <details className="mt-3 rounded-xl border border-slate-200 bg-slate-50 p-3" data-testid={testId}>
    <summary className="cursor-pointer text-sm font-semibold text-slate-700">Transcript</summary>
    <ul className="mt-3 max-h-80 space-y-2 overflow-y-auto pr-1">
      {lines.map((l, i) => (
        <li key={i} data-testid={`${testId}-line-${i}`} className={`rounded-lg px-3 py-2 text-sm break-words ${l.role === "user" ? "bg-white text-slate-900" : "bg-teal-50 text-teal-900"}`}>
          <span className="mr-1 text-xs font-semibold uppercase tracking-wide opacity-60">{l.role === "user" ? "You" : "Assistant"}</span> {l.content}
        </li>
      ))}
    </ul>
  </details>
);
