import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Loader2 } from "lucide-react";
import { toast } from "sonner";
import { api, errMsg } from "../lib/api";
import { AppShell, Hero, PageSkeleton, Fold } from "../components/app/AppShell";
import { OpenTimes } from "../components/practice/OpenTimes";
import { RunView } from "../components/practice/RunView";
import { LiveRound } from "../components/practice/LiveRound";
import { Lessons } from "../components/practice/Lessons";
import { BookingChart } from "../components/practice/BookingChart";
import { ReportCard } from "../components/practice/DrivingTest";
import { useReveal } from "../components/practice/useReveal";
import { OvernightButton, useNightly } from "../components/results/Overnight";
import { useNextStep, NextButton } from "../components/app/nextStep";
import { LockedStart, PersonaPreview, useOpenCount } from "../components/practice/Locked";

const Btn = ({ primary, onClick, busy, testId, children }) => (
  <button type="button" onClick={onClick} disabled={busy} data-testid={testId} className={`btn btn-lg ${primary ? "btn-primary" : "btn-outline"}`}>
    {busy && <Loader2 className="h-4 w-4 animate-spin" />}{children}
  </button>
);

const Actions = ({ s, step, busy, start, open }) => {
  if (!s.card_confirmed) return <LockedStart open={open} />;
  if (s.running) return <span className="inline-flex h-14 items-center gap-2 text-lg text-body" data-testid="practice-running"><Loader2 className="h-5 w-5 animate-spin" /> Practising…</span>;
  const retake = s.golive.enabled && s.can_test && <Btn onClick={() => start("/practice/test")} busy={busy} testId="start-driving-test-button">Retake driving test</Btn>;
  if (step?.key === "practice" && s.next_round <= 3) return <Btn primary onClick={() => start("/practice/rounds")} busy={busy} testId="start-round-button">Start a practice round</Btn>;
  if (step?.key === "test" && s.practice_more && !s.can_test) return <Btn primary onClick={() => start("/practice/focus")} busy={busy} testId="practice-more-button">Practice more</Btn>;
  if (step?.key === "test" && s.can_test) return <Btn primary onClick={() => start("/practice/test")} busy={busy} testId="start-driving-test-button">Take the driving test</Btn>;
  return <>{retake}<NextButton step={step} /></>;
};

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
  const [speed, setSpeed] = useState("2x");
  const shown = useReveal(s?.runs, ff, speed === "2x" ? 500 : speed === "ff" ? 150 : 1000);
  const open = useOpenCount();
  const { step, refresh } = useNextStep(s ? { cardConfirmed: s.card_confirmed, roundsDone: s.next_round > 3 || s.can_test, passed: s.golive.enabled } : null);
  const start = async (path) => {
    setBusy(true);
    try { await api.post(path); await load(); refresh?.(); } catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  if (!s) return <PageSkeleton testId="practice-loading" />;
  const runs = [...s.runs].reverse();
  const current = runs[0];
  const lastTest = runs.find((r) => r.kind === "test" && r.status === "done");
  const ffw = (id) => setFf((p) => ({ ...p, [id]: true }));
  const onSpeed = (k, id) => { setSpeed(k); if (k === "skip") ffw(id); };
  const rv = (r) => <RunView key={r.run_id} run={r} shown={shown} assistantName={s.assistant_name} onFastForward={ffw} />;
  return (
    <AppShell testId="practice-page">
      <Hero testId="practice-title" title={`${s.assistant_name} practices with pretend customers`} text="Chats built from your card. Nobody real is contacted.">
        <Actions s={s} step={step} busy={busy} start={start} open={open} />
      </Hero>
      {s.using && <p className="-mt-2 text-sm text-body" data-testid="ava-using-line">{s.assistant_name} is using: card v{s.using.card_version}, playbook v{s.using.playbook_version} ({s.using.kept} lesson{s.using.kept === 1 ? "" : "s"} kept)</p>}
      {!s.card_confirmed && <PersonaPreview assistantName={s.assistant_name} />}
      {current && <LiveRound key={current.run_id} run={current} shown={shown} assistantName={s.assistant_name} speed={speed} onSpeed={onSpeed} />}
      {!s.running && (
        <>
          <Lessons lessons={s.lessons} onLessons={(lessons) => setS((p) => ({ ...p, lessons }))} />
          {lastTest && <ReportCard run={lastTest} />}
          <BookingChart chart={s.chart} />
          {runs.length > 1 && <Fold title="Earlier rounds" count={runs.length - 1} testId="earlier-rounds-toggle"><div className="space-y-6">{runs.slice(1).map(rv)}</div></Fold>}
          <Fold title="Open times" testId="practice-open-times"><OpenTimes ot={s.open_times} /></Fold>
          <Fold title="Overnight practice" testId="practice-more-details"><Overnight /></Fold>
        </>
      )}
    </AppShell>
  );
}
