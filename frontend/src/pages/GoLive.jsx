import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Pause } from "lucide-react";
import { toast } from "sonner";
import { api, errMsg } from "../lib/api";
import { useAuth } from "../context/AuthContext";
import { AppShell, PageHeader, PageSkeleton, Panel } from "../components/app/AppShell";
import { AddPeople } from "../components/golive/AddPeople";
import { PeopleList, Bookings } from "../components/golive/PeopleList";
import { PaymentSettings } from "../components/golive/Payments";
import { IncomingPanel } from "../components/golive/IncomingPanel";
import { ResetDemo } from "../components/golive/ResetDemo";
import { useNextStep, NextButton, isCalling } from "../components/app/nextStep";

const DEMO_LOCKED = "Ava is still finishing her driving test on this demo account - try Practice, or check back in a few minutes.";

export default function GoLive() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [s, setS] = useState(null);
  const load = useCallback(() => api.get("/golive").then(({ data }) => setS(data)).catch((e) => toast.error(errMsg(e))), []);
  useEffect(() => { load(); const t = setInterval(load, 3000); return () => clearInterval(t); }, [load]);
  const { step, refresh } = useNextStep(s ? { passed: !s.locked, calling: isCalling(s) } : null);
  const act = (path) => api.post(path, { origin_url: window.location.origin }).then(() => { load(); refresh?.(); }).catch((e) => toast.error(errMsg(e)));
  if (!s) return <PageSkeleton testId="golive-loading" />;
  const agreed = s.people?.filter((p) => p.consent && !p.dnc).length || 0;
  const calling = s.running && !s.paused;
  return (
    <AppShell testId="golive-page">
      <PageHeader testId="golive-title" title="Go Live" sub={s.locked ? "Real calls to customers who agreed to hear from you." : `${s.assistant_name} calls people who agreed, one at a time, and books them into your open times.`}>
        {user?.is_demo && <ResetDemo onDone={load} />}
        {step?.key === "start" ? (
          <button type="button" onClick={() => act("/golive/start")} disabled={!agreed} data-testid="golive-start-button" className="btn btn-primary">Start calling</button>
        ) : <NextButton step={step} />}
      </PageHeader>
      {s.locked ? (
        <Panel testId="golive-locked" className="max-w-2xl">
          <p className="text-[15px] text-ink">{user?.is_demo ? DEMO_LOCKED : s.message}</p>
          <p className="mt-1 text-sm text-body">Go Live opens once the driving test is passed with your current card.</p>
          <button type="button" onClick={() => navigate("/practice")} data-testid="golive-locked-practice-link" className="btn btn-outline mt-5">Go to Practice</button>
        </Panel>
      ) : (
        <>
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-12" data-testid="golive-settings">
            <div className="min-w-0 lg:col-span-8"><PaymentSettings payment={s.payment} suggestion={s.payment_suggestion} money={s.money} onDone={load} /></div>
            <Panel title="Calling" className="lg:col-span-4">
              <p className="text-sm text-body" data-testid="golive-run-state">
                {calling ? "Calling now, 8am–9pm in each customer's time." : s.paused ? "Paused. No new calls will start." : `${agreed} agreed to be contacted. Calls run 8am–9pm their time.`}
              </p>
              {calling && <button type="button" onClick={() => act("/golive/pause")} data-testid="golive-pause-button" className="btn btn-outline mt-4"><Pause className="h-4 w-4" /> Pause all</button>}
              {!calling && step?.key !== "start" && (
                <button type="button" onClick={() => act("/golive/start")} disabled={!agreed} data-testid="golive-resume-button" className="btn btn-outline mt-4">{s.paused ? "Resume calling" : "Start calling"}</button>
              )}
            </Panel>
          </div>
          <AddPeople onDone={load} assistantName={s.assistant_name} />
          <PeopleList people={s.people} onChange={load} />
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
            <div className="lg:col-span-7"><Bookings bookings={s.bookings} money={s.money} /></div>
            <div className="lg:col-span-5"><IncomingPanel /></div>
          </div>
        </>
      )}
    </AppShell>
  );
}
