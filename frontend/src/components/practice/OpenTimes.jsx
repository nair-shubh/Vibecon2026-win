import { CalendarClock } from "lucide-react";

const fmt = (t) => { const [h, m] = t.split(":").map(Number); return `${h % 12 || 12}${m ? `:${String(m).padStart(2, "0")}` : ""}${h >= 12 && h < 24 ? "pm" : "am"}`; };

export const OpenTimes = ({ ot }) => (
  <section data-testid="open-times" className="rounded-panel border border-hairline bg-white p-5 sm:p-6">
    <h3 className="flex items-center gap-2 font-display text-lg font-medium text-ink"><CalendarClock className="h-5 w-5 text-ink" /> Open times used in practice</h3>
    {ot.note && <p data-testid="open-times-note" className="mt-1 text-sm font-medium text-amber-700">{ot.note}</p>}
    <ul className="mt-3 grid gap-1.5 text-sm sm:grid-cols-2">
      {ot.days.map((d) => (
        <li key={d.date} data-testid={`open-time-${d.date}`} className="flex justify-between gap-3 rounded-lg bg-soft px-3 py-1.5">
          <span className="font-medium capitalize text-body">{d.weekday} <span className="font-normal text-quiet">{d.date.slice(5)}</span></span>
          <span className="text-body">{d.windows.length ? d.windows.map(([a, b]) => `${fmt(a)}–${fmt(b)}`).join(", ") : "Closed"}</span>
        </li>
      ))}
    </ul>
  </section>
);
