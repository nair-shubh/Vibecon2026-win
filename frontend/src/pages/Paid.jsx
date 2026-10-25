import { CheckCircle2, XCircle } from "lucide-react";

export default function Paid() {
  const cancelled = new URLSearchParams(window.location.search).get("cancelled");
  return (
    <div data-testid="paid-page" className="flex min-h-screen items-center justify-center bg-page px-4">
      <div className="max-w-md rounded-3xl border border-slate-200 bg-white p-8 text-center">
        {cancelled ? <XCircle className="mx-auto h-10 w-10 text-slate-400" /> : <CheckCircle2 className="mx-auto h-10 w-10 text-emerald-600" />}
        <h1 className="mt-4 font-display text-2xl font-bold text-slate-900" data-testid="paid-title">{cancelled ? "Payment not completed" : "Thank you!"}</h1>
        <p className="mt-2 text-sm text-slate-600">{cancelled ? "No money was taken. You can use the link in your email to try again." : "Your payment went through. A confirmation email is on its way."}</p>
      </div>
    </div>
  );
}
