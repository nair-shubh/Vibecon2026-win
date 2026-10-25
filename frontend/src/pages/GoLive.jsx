import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Loader2, Pause, UserPlus } from "lucide-react";
import { toast } from "sonner";
import { api, errMsg } from "../lib/api";
import { useAuth } from "../context/AuthContext";
import { AppShell, Hero, PageSkeleton, Panel, Fold } from "../components/app/AppShell";
import { AddPeople } from "../components/golive/AddPeople";
import { PeopleList, Bookings } from "../components/golive/PeopleList";
import { PaymentSettings } from "../components/golive/Payments";
import { IncomingPanel } from "../components/golive/IncomingPanel";
import { ResetDemo } from "../components/golive/ResetDemo";
import { useNextStep, NextButton, isCalling } from "../components/app/nextStep";

const DEMO_LOCKED = "Ava is still finishing her driving test on this demo account - try Practice, or check back in a few minutes.";
const usd = (n) => `$${Number(n || 0).toLocaleString(undefined, { maximumFractionDigits: 2 })}`;
const isToday = (iso) => iso && new Date(iso).toDateString() === new Date().toDateString();

const Num = ({ label, value, testId }) => (
  <div className="min-w-[120px]">
    <p className="text-[32px] font-normal leading-none tracking-[-0.03em] text-ink" data-testid={testId}>{value}</p>
    <p className="mt-1 text-sm text-body">{label}</p>
  </div>
);

const LiveCall = ({ p }) => (
  <section data-testid="golive-live-call" className="flex items-center gap-4 rounded-panel border border-ink bg-white p-6 sm:p-8">
    <Loader2 className="h-6 w-6 shrink-0 animate-spin text-ink" />
    <div className="min-w-0">
      <p className="text-2xl font-medium tracking-[-0.02em] text-ink">Calling {p.name.split(" ")[0]} now…</p>
      <p className="mt-1 text-sm text-body">{p.phone || "Ringing"} · you'll see the outcome here when it ends.</p>
    </div>
  </section>
);

export default function GoLive() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [s, setS] = useState(null);
  const load = useCallback(() => api.get("/golive").then(({ data }) => setS(data)).catch((e) => toast.error(errMsg(e))), []);
  useEffect(() => { load(); const t = setInterval(load, 3000); return () => clearInterval(t); }, [load]);
  const { step, refresh } = useNextStep(s ? { passed: !s.locked, calling: isCalling(s) } : null);
  const act = (path) => api.post(path, { origin_url: window.location.origin }).then(() => { load(); refresh?.(); }).catch((e) => toast.error(errMsg(e)));
  if (!s) return <PageSkeleton testId="golive-loading" />;
  const people = s.people || [];
  const agreed = people.filter((p) => p.consent && !p.dnc).length;
  const ready = people.filter((p) => p.consent && !p.dnc && ["waiting", "callback"].includes(p.status) && !p.waiting_window).length;
  const bookedToday = (s.bookings || []).filter((b) => isToday(b.created_at)).length;
  const calling = s.running && !s.paused;
  const live = people.find((p) => p.status === "calling");
  return (
    <AppShell testId="golive-page">
      <Hero testId="golive-title" title="Go Live" text={s.locked ? "Real calls to customers who agreed to hear from you." : `${s.assistant_name} calls people who agreed, one at a time, and books them in.`}
        aside={!s.locked && (
          <div className="mt-8 flex flex-wrap gap-10" data-testid="golive-hero-numbers">
            <Num label="People ready" value={ready} testId="golive-ready-count" />
            <Num label="Booked today" value={bookedToday} testId="golive-booked-today" />
            <Num label="Money today" value={usd(s.money?.today)} testId="golive-money-today" />
          </div>
        )}>
        {user?.is_demo && <ResetDemo onDone={load} />}
        {s.locked ? null : step?.key === "start" ? (
          <button type="button" onClick={() => act("/golive/start")} disabled={!agreed} data-testid="golive-start-button" className="btn btn-lg btn-primary">Start calling</button>
        ) : <NextButton step={step} />}
        {!s.locked && calling && <button type="button" onClick={() => act("/golive/pause")} data-testid="golive-pause-button" className="btn btn-lg btn-outline"><Pause className="h-4 w-4" /> Pause all</button>}
        {!s.locked && !calling && step?.key !== "start" && (
          <button type="button" onClick={() => act("/golive/start")} disabled={!agreed} data-testid="golive-resume-button" className="btn btn-lg btn-outline">{s.paused ? "Resume calling" : "Start calling"}</button>
        )}
        {!s.locked && <button type="button" onClick={() => api.post("/golive/people/me").then(load).catch((e) => toast.error(errMsg(e)))} data-testid="hero-add-me-button" className="btn btn-lg btn-outline"><UserPlus className="h-4 w-4" /> Add me as a test customer</button>}
      </Hero>
      {s.locked ? (
        <Panel testId="golive-locked" className="max-w-2xl">
          <p className="text-lg text-ink">{user?.is_demo ? DEMO_LOCKED : s.message}</p>
          <p className="mt-2 text-sm text-body">Opens once the driving test is passed with your current card.</p>
          <button type="button" onClick={() => navigate("/practice")} data-testid="golive-locked-practice-link" className="btn btn-lg btn-primary mt-6">Go to Practice</button>
        </Panel>
      ) : (
        <>
          {s.using && <p className="text-sm text-body" data-testid="ava-using-line">{s.assistant_name} is using: card v{s.using.card_version}, playbook v{s.using.playbook_version} ({s.using.kept} lesson{s.using.kept === 1 ? "" : "s"} kept)</p>}
          {live && <LiveCall p={live} />}
          <p className="text-sm text-body" data-testid="golive-run-state">
            {calling ? "Calling now, 8am–9pm in each customer's time." : s.paused ? "Paused. No new calls will start." : `${agreed} agreed to be contacted. Calls run 8am–9pm their time.`}
          </p>
          <PeopleList people={people} onChange={load} />
          <Fold title="Add customers" testId="golive-add-fold"><AddPeople onDone={load} assistantName={s.assistant_name} /></Fold>
          <Fold title="Payments" testId="golive-settings"><PaymentSettings payment={s.payment} suggestion={s.payment_suggestion} money={s.money} onDone={load} /></Fold>
          <Fold title="Bookings" count={(s.bookings || []).length} testId="golive-bookings-fold"><Bookings bookings={s.bookings} money={s.money} /></Fold>
          <Fold title="Incoming calls" testId="golive-incoming-fold"><IncomingPanel /></Fold>
        </>
      )}
    </AppShell>
  );
}
