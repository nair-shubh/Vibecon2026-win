import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowLeft, Loader2, Lock, PhoneCall, Pause } from "lucide-react";
import { toast } from "sonner";
import { api, errMsg } from "../lib/api";
import { useAuth } from "../context/AuthContext";
import { AppHeader } from "../components/onboarding/Shell";
import { AddPeople } from "../components/golive/AddPeople";
import { PeopleList, Bookings } from "../components/golive/PeopleList";
import { PaymentSettings } from "../components/golive/Payments";
import { IncomingPanel } from "../components/golive/IncomingPanel";
import { ResetDemo } from "../components/golive/ResetDemo";

export default function GoLive() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [s, setS] = useState(null);
  const load = useCallback(() => api.get("/golive").then(({ data }) => setS(data)).catch((e) => toast.error(errMsg(e))), []);
  useEffect(() => { load(); const t = setInterval(load, 3000); return () => clearInterval(t); }, [load]);
  const act = (path) => api.post(path, { origin_url: window.location.origin }).then(load).catch((e) => toast.error(errMsg(e)));
  if (!s) return <div data-testid="golive-loading" className="flex min-h-screen items-center justify-center bg-page"><Loader2 className="h-6 w-6 animate-spin text-slate-400" /></div>;
  const agreed = s.people?.filter((p) => p.consent && !p.dnc).length || 0;
  return (
    <div data-testid="golive-page" className="min-h-screen bg-page">
      <AppHeader nav email={user?.email} onLogout={async () => { await logout(); navigate("/", { replace: true }); }} />
      <main className="mx-auto max-w-5xl space-y-6 px-4 pb-24 pt-6 md:px-8 md:pt-10">
        <button type="button" onClick={() => navigate("/practice")} data-testid="back-to-practice" className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-500 hover:text-slate-800"><ArrowLeft className="h-4 w-4" /> Practice</button>
        <div className="flex flex-wrap items-end justify-between gap-3">
          <h1 className="font-display text-4xl font-bold tracking-tight text-slate-900 sm:text-5xl" data-testid="golive-title">Go Live</h1>
          {user?.is_demo && <ResetDemo onDone={load} />}
        </div>
        {s.locked ? (
          <div data-testid="golive-locked" className="rounded-3xl border border-amber-200 bg-amber-50 p-6">
            <p className="flex items-center gap-2 font-semibold text-amber-900"><Lock className="h-4 w-4" /> {user?.is_demo ? "Ava is still finishing her driving test on this demo account - try Practice, or check back in a few minutes." : s.message}</p>
            <button type="button" onClick={() => navigate("/practice")} data-testid="golive-locked-practice-link" className="mt-3 text-sm font-semibold text-amber-900 underline">Go to Practice</button>
          </div>
        ) : (
          <>
            <div className="flex flex-wrap items-center gap-3 rounded-3xl border border-slate-200/80 bg-white p-5">
              <p className="mr-auto text-sm text-slate-600" data-testid="golive-run-state">
                {s.running && !s.paused ? `${s.assistant_name} is calling agreed people one at a time, 8am–9pm their time.` : s.paused ? "Paused. No new calls will start." : `${agreed} agreed to be contacted.`}
              </p>
              {(!s.running || s.paused) && (
                <button type="button" onClick={() => act("/golive/start")} disabled={!agreed} data-testid="golive-start-button"
                  className="inline-flex h-11 items-center gap-2 rounded-full bg-teal-700 px-6 text-sm font-semibold text-white hover:bg-teal-800 disabled:cursor-not-allowed disabled:bg-slate-300">
                  <PhoneCall className="h-4 w-4" /> {s.paused ? "Resume" : "Start"}
                </button>
              )}
              {s.running && !s.paused && (
                <button type="button" onClick={() => act("/golive/pause")} data-testid="golive-pause-button"
                  className="inline-flex h-11 items-center gap-2 rounded-full border border-slate-300 bg-white px-6 text-sm font-semibold text-slate-800 hover:bg-slate-50">
                  <Pause className="h-4 w-4" /> Pause all
                </button>
              )}
            </div>
            <IncomingPanel />
            <PaymentSettings payment={s.payment} suggestion={s.payment_suggestion} money={s.money} onDone={load} />
            <Bookings bookings={s.bookings} />
            <AddPeople onDone={load} assistantName={s.assistant_name} />
            <PeopleList people={s.people} onChange={load} />
          </>
        )}
      </main>
    </div>
  );
}
