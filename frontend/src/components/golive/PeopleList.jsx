import { useState } from "react";
import { Loader2 } from "lucide-react";
import { toast } from "sonner";
import { api, API, errMsg } from "../../lib/api";
import { Transcript } from "../card/Transcript";
import { BookingPayment } from "./Payments";

const EmailEdit = ({ p, onChange }) => {
  const [v, setV] = useState(p.email || "");
  const save = () => v !== (p.email || "") && api.patch(`/golive/people/${p.person_id}`, { email: v }).then(onChange).catch((err) => toast.error(errMsg(err)));
  return (
    <input type="email" value={v} onChange={(e) => setV(e.target.value)} onBlur={save} placeholder="Email (optional)"
      data-testid={`person-email-${p.person_id}`} className="mt-2 h-9 w-full max-w-xs rounded-lg border border-slate-200 px-3 text-sm" />
  );
};

const STATUS = {
  waiting: ["Waiting", "bg-slate-100 text-slate-700"], calling: ["Calling now…", "bg-teal-100 text-teal-800"],
  no_answer: ["No answer", "bg-slate-100 text-slate-600"], not_interested: ["Not interested", "bg-slate-100 text-slate-600"],
  dnc: ["Do Not Call", "bg-red-100 text-red-700"], failed: ["Couldn't call", "bg-amber-100 text-amber-800"],
  called_in: ["Called in", "bg-indigo-50 text-indigo-800"],
};

const statusOf = (p) => {
  if (p.status === "booked") return [`Booked ${p.booked_label}`, "bg-emerald-100 text-emerald-800"];
  if (p.status === "callback") return [`Call back ${p.callback_label || "later"}`, "bg-sky-100 text-sky-800"];
  if (!p.consent && p.status === "waiting") return ["Not agreed yet", "bg-slate-50 text-slate-500"];
  if (p.waiting_window) return ["Waiting until 8am their time", "bg-amber-50 text-amber-800"];
  return STATUS[p.status] || STATUS.waiting;
};

const Row = ({ p, onChange }) => {
  const [label, cls] = statusOf(p);
  const toggle = (e) => api.patch(`/golive/people/${p.person_id}`, { consent: e.target.checked }).then(onChange).catch((err) => toast.error(errMsg(err)));
  return (
    <li data-testid={`person-${p.person_id}`} className="rounded-2xl border border-slate-200 bg-white p-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="font-semibold text-slate-900">{p.name} <span className="ml-1 text-sm font-normal text-slate-500">{p.phone_display}</span>
            {p.source === "inbound" && <span className="ml-2 rounded-full bg-indigo-50 px-2 py-0.5 text-xs font-semibold text-indigo-800" data-testid={`called-in-${p.person_id}`}>Called in</span>}
            {p.last_direction === "inbound" && <span className="ml-2 rounded-full bg-indigo-100 px-2 py-0.5 text-xs font-semibold text-indigo-800" data-testid={`incoming-${p.person_id}`}>Incoming</span>}</p>
          {p.note && <p className="text-sm text-slate-600 break-words">{p.note}</p>}
          <EmailEdit key={p.email || ""} p={p} onChange={onChange} />
        </div>
        <span data-testid={`person-status-${p.person_id}`} className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold ${cls}`}>
          {p.status === "calling" && <Loader2 className="h-3 w-3 animate-spin" />}{label}
        </span>
      </div>
      <label className={`mt-3 flex items-center gap-2 text-sm ${p.dnc ? "text-slate-400" : "text-slate-700"}`}>
        <input type="checkbox" checked={p.consent} disabled={p.dnc} onChange={toggle} data-testid={`person-consent-${p.person_id}`} className="h-4 w-4 accent-teal-700" />
        This person agreed to be contacted
      </label>
      {p.is_owner && (
        <p className="mt-2 flex flex-wrap items-center gap-2 text-xs text-slate-500" data-testid={`owner-test-${p.person_id}`}>
          Your own number: any time of day, up to 10 test calls a day ({p.owner_calls_left} left today).
          {p.consent && !p.dnc && !["waiting", "callback", "calling"].includes(p.status) && p.owner_calls_left > 0 && (
            <button type="button" onClick={() => api.post(`/golive/people/${p.person_id}/again`).then(onChange).catch((err) => toast.error(errMsg(err)))}
              data-testid={`call-me-again-${p.person_id}`} className="rounded-full border border-slate-300 px-3 py-1 font-semibold text-slate-700 hover:bg-slate-50">Call me again</button>
          )}
        </p>
      )}
      {p.summary && <p data-testid={`person-summary-${p.person_id}`} className="mt-2 text-sm text-slate-800 break-words">{p.summary}</p>}
      {p.has_recording && <audio controls preload="none" src={`${API}/golive/people/${p.person_id}/recording`} data-testid={`person-recording-${p.person_id}`} className="mt-3 w-full" />}
      {p.transcript_object?.length > 0 && <Transcript lines={p.transcript_object} testId={`person-transcript-${p.person_id}`} />}
    </li>
  );
};

export const PeopleList = ({ people, onChange }) => (
  <section data-testid="people-list">
    <h3 className="mb-3 font-display text-lg font-bold text-slate-900">Customers ({people.length})</h3>
    {people.length === 0 ? <p className="text-sm text-slate-500" data-testid="people-empty">No one yet. Add people above.</p>
      : <ul className="space-y-3">{people.map((p) => <Row key={p.person_id} p={p} onChange={onChange} />)}</ul>}
  </section>
);

export const Bookings = ({ bookings }) => (
  <section data-testid="upcoming-bookings" className="rounded-3xl border border-slate-200/80 bg-white p-5 sm:p-6">
    <h3 className="font-display text-lg font-bold text-slate-900">Upcoming bookings</h3>
    {bookings.length === 0 ? <p className="mt-2 text-sm text-slate-500" data-testid="bookings-empty">No bookings yet.</p> : (
      <ul className="mt-3 divide-y divide-slate-100">
        {bookings.map((b) => (
          <li key={b.booking_id} data-testid={`booking-${b.booking_id}`} className="flex flex-wrap items-baseline justify-between gap-2 py-3">
            <div className="min-w-0"><p className="font-semibold text-slate-900">{b.label} · {b.name}</p>{b.note && <p className="text-sm text-slate-600 break-words">{b.note}</p>}</div>
            <BookingPayment b={b} />
          </li>
        ))}
      </ul>
    )}
  </section>
);
