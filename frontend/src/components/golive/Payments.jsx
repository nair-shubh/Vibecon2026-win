import { useEffect, useState } from "react";
import { CreditCard } from "lucide-react";
import { toast } from "sonner";
import { api, errMsg } from "../../lib/api";

const usd = (n) => `$${Number(n || 0).toLocaleString(undefined, { minimumFractionDigits: n % 1 ? 2 : 0, maximumFractionDigits: 2 })}`;

export const PaymentSettings = ({ payment, suggestion, money, onDone }) => {
  const init = payment || suggestion;
  const [amount, setAmount] = useState(init ? String(init.amount) : "");
  const [label, setLabel] = useState(init?.label || "");
  useEffect(() => { if (payment) { setAmount(String(payment.amount)); setLabel(payment.label); } }, [payment]);
  const save = (body) => api.put("/golive/payment", body).then(() => { toast.success(body.amount ? "Saved" : "Payment links turned off"); onDone(); }).catch((e) => toast.error(errMsg(e)));
  return (
    <section data-testid="payment-settings" className="rounded-3xl border border-slate-200/80 bg-white p-5 sm:p-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h3 className="flex items-center gap-2 font-display text-lg font-bold text-slate-900"><CreditCard className="h-4 w-4" /> What customers pay when they book</h3>
          <p className="mt-1 text-sm text-slate-600">
            {payment ? `Each booking gets a ${usd(payment.amount)} ${payment.label} payment link.` : "No amount set, so no payment links are sent."}
            {!payment && suggestion && " We filled this in from your card. Save to use it."}
          </p>
        </div>
        <div className="flex gap-6 text-right">
          <div><p className="text-xs text-slate-500">Collected today</p><p className="font-display text-2xl font-bold text-slate-900" data-testid="money-today">{usd(money?.today)}</p></div>
          <div><p className="text-xs text-slate-500">Total collected</p><p className="font-display text-2xl font-bold text-slate-900" data-testid="money-total">{usd(money?.total)}</p></div>
        </div>
      </div>
      <div className="mt-4 flex flex-wrap items-end gap-3">
        <label className="text-sm text-slate-700">Amount ($)
          <input type="number" min="0.5" max="5000" step="0.01" value={amount} onChange={(e) => setAmount(e.target.value)} data-testid="payment-amount-input"
            className="mt-1 block h-11 w-32 rounded-xl border border-slate-300 px-3" />
        </label>
        <label className="text-sm text-slate-700">Label
          <input value={label} maxLength={40} onChange={(e) => setLabel(e.target.value)} placeholder="deposit, visit fee" data-testid="payment-label-input"
            className="mt-1 block h-11 w-56 rounded-xl border border-slate-300 px-3" />
        </label>
        <button type="button" onClick={() => save({ amount: amount === "" ? null : Number(amount), label })} data-testid="payment-save-button"
          className="h-11 rounded-full bg-slate-900 px-6 text-sm font-semibold text-white hover:bg-slate-800">Save</button>
        {payment && <button type="button" onClick={() => { setAmount(""); save({ amount: null, label: "" }); }} data-testid="payment-clear-button"
          className="h-11 rounded-full border border-slate-300 px-5 text-sm font-semibold text-slate-700 hover:bg-slate-50">No payment</button>}
      </div>
      <p className="mt-4 text-xs text-slate-500" data-testid="payment-small-print">Payments go to the platform account for now; paying businesses directly (Stripe Connect) is coming soon.</p>
    </section>
  );
};

const payStatus = (p) => {
  if (!p) return null;
  if (p.status === "paid") return [`Paid ${usd(p.amount)} at ${p.paid_label || ""}`, "bg-emerald-100 text-emerald-800"];
  if (p.status === "link_sent") return [`Link sent to ${p.emailed_to}`, "bg-sky-100 text-sky-800"];
  if (p.status === "expired") return ["Expired", "bg-slate-100 text-slate-600"];
  if (p.status === "no_email") return ["No email. Copy link to send it yourself", "bg-amber-100 text-amber-800"];
  if (p.status === "not_sent") return ["Not sent. Copy link to send it yourself", "bg-amber-100 text-amber-800"];
  return [p.error || "Couldn't create the payment link", "bg-red-100 text-red-700"];
};

export const BookingPayment = ({ b }) => {
  const s = payStatus(b.payment);
  if (!s) return null;
  const copy = () => navigator.clipboard.writeText(b.payment.url).then(() => toast.success("Link copied")).catch(() => toast.error("Couldn't copy"));
  return (
    <div className="flex flex-wrap items-center gap-2">
      <span className={`rounded-full px-3 py-1 text-xs font-semibold ${s[1]}`} data-testid={`booking-payment-${b.booking_id}`}>{s[0]}</span>
      {b.payment.url && !["paid", "expired"].includes(b.payment.status) && (
        <button type="button" onClick={copy} data-testid={`booking-copy-link-${b.booking_id}`} className="rounded-full border border-slate-300 px-3 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-50">Copy link</button>
      )}
    </div>
  );
};
