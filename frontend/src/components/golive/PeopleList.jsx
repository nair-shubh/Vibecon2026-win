import { useState } from "react";
import { Loader2, Mic } from "lucide-react";
import { toast } from "sonner";
import { api, API, errMsg } from "../../lib/api";
import { Transcript } from "../card/Transcript";
import { BookingPayment } from "./Payments";
import { Sheet, SheetContent, SheetHeader, SheetTitle, SheetDescription } from "../ui/sheet";

const EmailEdit = ({ p, onChange }) => {
  const [v, setV] = useState(p.email || "");
  const save = () => v !== (p.email || "") && api.patch(`/golive/people/${p.person_id}`, { email: v }).then(onChange).catch((err) => toast.error(errMsg(err)));
  return (
    <input type="email" value={v} onChange={(e) => setV(e.target.value)} onBlur={save} placeholder="Email (optional)"
      data-testid={`person-email-${p.person_id}`} className="h-10 w-full rounded-lg border border-hairline px-3 text-sm" />
  );
};

const STATUS = {
  waiting: "Waiting", calling: "Calling now…", no_answer: "No answer", not_interested: "Not interested",
  dnc: "Do Not Call", failed: "Couldn't call", called_in: "Called in",
};

const statusOf = (p) => {
  if (p.status === "booked") return `Booked ${p.booked_label}`;
  if (p.status === "callback") return `Call back ${p.callback_label || "later"}`;
  if (!p.consent && p.status === "waiting") return "Not agreed yet";
  if (p.waiting_window) return "Waiting until 8am their time";
  return STATUS[p.status] || STATUS.waiting;
};

const Badge = ({ p }) => (
  <span data-testid={`person-status-${p.person_id}`} className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-md px-2 py-0.5 text-xs ${p.status === "booked" ? "bg-ink text-white" : p.status === "dnc" ? "bg-red-50 text-red-700" : "bg-fill text-ink"}`}>
    {p.status === "calling" && <Loader2 className="h-3 w-3 animate-spin" />}{statusOf(p)}
  </span>
);

const Consent = ({ p, onChange }) => {
  const toggle = (e) => api.patch(`/golive/people/${p.person_id}`, { consent: e.target.checked }).then(onChange).catch((err) => toast.error(errMsg(err)));
  return <input type="checkbox" checked={p.consent} disabled={p.dnc} onChange={toggle} onClick={(e) => e.stopPropagation()} aria-label="Agreed to be contacted" data-testid={`person-consent-${p.person_id}`} className="h-4 w-4 accent-black" />;
};

const Drawer = ({ p, onClose, onChange }) => (
  <Sheet open={!!p} onOpenChange={(o) => !o && onClose()}>
    <SheetContent data-testid="person-drawer" className="w-full overflow-y-auto border-hairline sm:max-w-lg">
      {p && (
        <>
          <SheetHeader className="text-left">
            <SheetTitle className="text-xl font-medium tracking-[-0.02em]">{p.name}</SheetTitle>
            <SheetDescription>{p.phone_display}{p.note ? ` · ${p.note}` : ""}</SheetDescription>
          </SheetHeader>
          <div className="mt-6 space-y-6">
            <div className="flex items-center justify-between gap-3"><Badge p={p} />
              <label className="flex items-center gap-2 text-sm text-body"><Consent p={p} onChange={onChange} /> Agreed to be contacted</label></div>
            <EmailEdit key={p.email || ""} p={p} onChange={onChange} />
            {p.is_owner && (
              <div className="flex flex-wrap items-center gap-3 text-sm text-body" data-testid={`owner-test-${p.person_id}`}>
                Your own number: any time, up to 10 test calls a day ({p.owner_calls_left} left today).
                {p.consent && !p.dnc && !["waiting", "callback", "calling"].includes(p.status) && p.owner_calls_left > 0 && (
                  <button type="button" onClick={() => api.post(`/golive/people/${p.person_id}/again`).then(onChange).catch((err) => toast.error(errMsg(err)))}
                    data-testid={`call-me-again-${p.person_id}`} className="btn btn-outline h-9 px-3 text-sm">Call me again</button>
                )}
              </div>
            )}
            {p.summary && <div><p className="eyebrow text-quiet">Summary</p><p data-testid={`person-summary-${p.person_id}`} className="mt-2 text-[15px] text-ink">{p.summary}</p></div>}
            {p.grade?.steps && (
              <div data-testid={`person-grade-${p.person_id}`}><p className="eyebrow text-quiet">Grade</p>
                <ul className="mt-2 divide-y divide-hairline">{Object.entries(p.grade.steps).map(([k, v]) => (
                  <li key={k} className="flex justify-between py-2 text-sm"><span className="text-body">{v.label || k}</span><span className={v.pass ? "text-ink" : "text-red-700"}>{v.pass ? "Pass" : "Miss"}</span></li>))}</ul>
              </div>
            )}
            {p.has_recording && <audio controls preload="none" src={`${API}/golive/people/${p.person_id}/recording`} data-testid={`person-recording-${p.person_id}`} className="w-full" />}
            {p.transcript_object?.length > 0 && <Transcript lines={p.transcript_object} testId={`person-transcript-${p.person_id}`} />}
          </div>
        </>
      )}
    </SheetContent>
  </Sheet>
);

export const PeopleList = ({ people, onChange }) => {
  const [openId, setOpenId] = useState(null);
  const open = people.find((p) => p.person_id === openId);
  return (
    <section data-testid="people-list" className="overflow-hidden rounded-panel border border-hairline bg-white">
      <div className="flex items-baseline justify-between border-b border-hairline px-5 py-4">
        <h2 className="text-lg font-medium tracking-[-0.01em] text-ink">Customers</h2><span className="eyebrow text-quiet">{people.length}</span>
      </div>
      {people.length === 0 ? <p className="px-5 py-6 text-sm text-body" data-testid="people-empty">No one yet. Add yourself as a test customer to hear Ava.</p> : (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[720px] text-left text-sm">
            <thead><tr className="border-b border-hairline text-body">
              {["Name", "Phone", "Consent", "Status", "Last outcome", "Recording"].map((h) => <th key={h} className="px-5 py-2.5 font-normal">{h}</th>)}
            </tr></thead>
            <tbody className="divide-y divide-hairline">
              {people.map((p) => (
                <tr key={p.person_id} data-testid={`person-${p.person_id}`} onClick={() => setOpenId(p.person_id)} className="cursor-pointer hover:bg-soft">
                  <td className="px-5 py-3 text-ink">{p.name}{p.source === "inbound" && <span className="ml-2 text-xs text-body" data-testid={`called-in-${p.person_id}`}>Called in</span>}</td>
                  <td className="whitespace-nowrap px-5 py-3 text-body">{p.phone_display}</td>
                  <td className="px-5 py-3"><Consent p={p} onChange={onChange} /></td>
                  <td className="px-5 py-3"><Badge p={p} /></td>
                  <td className="max-w-[280px] truncate px-5 py-3 text-body">{p.summary || "–"}</td>
                  <td className="px-5 py-3 text-body">{p.has_recording ? <Mic className="h-4 w-4" aria-label="Has recording" /> : "–"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <Drawer p={open} onClose={() => setOpenId(null)} onChange={onChange} />
    </section>
  );
};

export const Bookings = ({ bookings, money }) => (
  <section data-testid="upcoming-bookings" className="rounded-panel border border-hairline bg-white p-5">
    <div className="flex items-baseline justify-between gap-3">
      <h2 className="text-lg font-medium tracking-[-0.01em] text-ink">Upcoming bookings</h2>
      {money && <span className="text-sm text-body" data-testid="bookings-money">${Number(money.total || 0).toLocaleString()} collected</span>}
    </div>
    {bookings.length === 0 ? <p className="mt-2 text-sm text-body" data-testid="bookings-empty">No bookings yet.</p> : (
      <ul className="mt-2 divide-y divide-hairline">
        {bookings.map((b) => (
          <li key={b.booking_id} data-testid={`booking-${b.booking_id}`} className="flex flex-wrap items-baseline justify-between gap-2 py-3">
            <div className="min-w-0"><p className="text-[15px] text-ink">{b.label} · {b.name}</p>{b.note && <p className="text-sm text-body break-words">{b.note}</p>}</div>
            <BookingPayment b={b} />
          </li>
        ))}
      </ul>
    )}
  </section>
);
