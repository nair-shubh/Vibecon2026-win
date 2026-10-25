import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Loader2 } from "lucide-react";
import { toast } from "sonner";
import { api, errMsg } from "../lib/api";
import { AppShell, PageHeader, PageSkeleton, Panel, Details } from "../components/app/AppShell";
import { OpenTimes } from "../components/practice/OpenTimes";
import { RunView } from "../components/practice/RunView";
import { Lessons } from "../components/practice/Lessons";
import { BookingChart } from "../components/practice/BookingChart";
import { ReportCard } from "../components/practice/DrivingTest";
import { useReveal } from "../components/practice/useReveal";
import { OvernightButton, useNightly } from "../components/results/Overnight";

const Btn = ({ primary, onClick, busy, testId, children, disabled }) => (
  <button type="button" onClick={onClick} disabled={busy || disabled} data-testid={testId} className={`btn ${primary ? "btn-primary" : "btn-outline"}`}>
    {busy && <Loader2 className="h-4 w-4 animate-spin" />}{children}
  </button>
);

const Actions = ({ s, busy, start, navigate }) => {
  if (!s.card_confirmed) return <Btn primary onClick={() => navigate("/card")} testId="confirm-card-first-link">Confirm your card</Btn>;
  if (s.running) return <span className="inline-flex h-12 items-center gap-2 text-sm text-body" data-testid="practice-running"><Loader2 className="h-4 w-4 animate-spin" /> Practising…</span>;
  const goLive = () => api.post("/practice/go-live").then(() => navigate("/golive")).catch((e) => toast.error(errMsg(e)));
  const round = s.next_round <= 3 && <Btn primary={!s.can_test} onClick={() => start("/practice/rounds")} busy={busy} testId="start-round-button">Run next round</Btn>;
  if (s.practice_more) return <Btn primary onClick={() => start("/practice/focus")} busy={busy} testId="practice-more-button">Practice more</Btn>;
  if (s.golive.enabled)
    return <>{s.can_test && <Btn onClick={() => start("/practice/test")} busy={busy} testId="start-driving-test-button">Retake driving test</Btn>}<Btn primary onClick={goLive} testId="go-live-button">Go Live</Btn></>;
  if (s.can_test) return <>{round}<Btn primary onClick={() => start("/practice/test")} busy={busy} testId="start-driving-test-button">Take driving test</Btn></>;
  if (round) return round;
  return (
    <div className="flex flex-col items-stretch gap-1 sm:items-end">
      <Btn primary onClick={goLive} disabled={!s.golive.enabled} testId="go-live-button">Go Live</Btn>
      {!s.golive.enabled && <p data-testid="go-live-locked" className="text-xs text-body">{s.golive.message}</p>}
    </div>
  );
};

const Big = ({ label, value, testId }) => (
  <div className="rounded-panel border border-hairline p-4 sm:p-5">
    <p className="text-xs text-body sm:text-sm">{label}</p>
    <p className="mt-1 text-[28px] font-normal leading-none tracking-[-0.03em] text-ink sm:text-[40px]" data-testid={testId}>{value}</p>
  </div>
);

const Overnight = () => {
  const [s, load] = useNightly();
  return (
    <div className="flex flex-wrap items-center justify-between gap-3" data-testid="practice-overnight">
      <p className="text-sm text-body">Practice on look-alikes of your hardest real calls. Also runs by itself around 2am.</p>
      <OvernightButton s={s} onStarted={load} />
    </div>
  );
};

export default function Practice() {
  const navigate = useNavigate();
  const [s, setS] = useState(null);
  const [busy, setBusy] = useState(false);
  const [ff, setFf] = useState({});
  const load = useCallback(() => api.get("/practice").then(({ data }) => setS(data)).catch((e) => {
    if (e.response?.status === 400 || e.response?.status === 404) navigate("/card", { replace: true });
    else toast.error(errMsg(e));
  }), [navigate]);
  useEffect(() => { load(); }, [load]);
  useEffect(() => { if (!s?.running) return undefined; const t = setInterval(load, 1000); return () => clearInterval(t); }, [s?.running, load]);
  const shown = useReveal(s?.runs, ff);
  const start = async (path) => {
    setBusy(true);
    try { await api.post(path); await load(); } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  if (!s) return <PageSkeleton testId="practice-loading" />;
  const runs = [...s.runs].reverse();
  const current = runs[0];
  const lastTest = runs.find((r) => r.kind === "test" && r.status === "done");
  const lastDone = runs.find((r) => r.status === "done");
  const rate = lastDone?.conversations.length ? `${Math.round((100 * lastDone.booked) / lastDone.conversations.length)}%` : "–";
  const mistakes = lastDone ? lastDone.conversations.reduce((n, c) => n + (c.grade?.mistakes?.length || 0), 0) : 0;
  const waiting = s.lessons.filter((l) => l.status === "proposed").length;
  const ffw = (id) => setFf((p) => ({ ...p, [id]: true }));
  return (
    <AppShell testId="practice-page">
      <PageHeader testId="practice-title" title="Practice" sub={`${s.assistant_name} chats with pretend customers for ${s.business_name}, using only your card. Nobody real is contacted.`}>
        <Actions s={s} busy={busy} start={start} navigate={navigate} />
      </PageHeader>
      <div className="grid grid-cols-3 gap-3 sm:gap-4">
        <Big label="Booking rate this round" value={rate} testId="practice-rate" />
        <Big label="Mistakes caught" value={mistakes} testId="practice-mistakes" />
        <Big label="Lessons waiting" value={waiting} testId="practice-lessons-waiting" />
      </div>
      <BookingChart chart={s.chart} />
      {s.runs.length === 0 ? (
        <Panel testId="practice-empty"><p className="text-body">No rounds yet. Run the first round to watch {s.assistant_name} practice.</p></Panel>
      ) : (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          <div className="space-y-6 lg:col-span-8">
            {current && <RunView run={current} shown={shown} assistantName={s.assistant_name} onFastForward={ffw} />}
            {runs.length > 1 && (
              <Details label={`Show earlier rounds (${runs.length - 1})`} testId="earlier-rounds-toggle">
                <div className="space-y-6">{runs.slice(1).map((r) => <RunView key={r.run_id} run={r} shown={shown} assistantName={s.assistant_name} onFastForward={ffw} />)}</div>
              </Details>
            )}
          </div>
          <aside className="space-y-6 lg:col-span-4">
            {lastTest && <ReportCard run={lastTest} />}
            <Lessons lessons={s.lessons} onLessons={(lessons) => setS((p) => ({ ...p, lessons }))} />
          </aside>
        </div>
      )}
      <Panel>
        <Details label="Open times and overnight practice" testId="practice-more-details">
          <div className="space-y-5"><OpenTimes ot={s.open_times} /><Overnight /></div>
        </Details>
      </Panel>
    </AppShell>
  );
}
