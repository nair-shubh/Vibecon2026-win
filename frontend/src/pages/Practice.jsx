import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowLeft, Loader2, Play, GraduationCap, RotateCcw } from "lucide-react";
import { toast } from "sonner";
import { api, errMsg } from "../lib/api";
import { useAuth } from "../context/AuthContext";
import { AppHeader } from "../components/onboarding/Shell";
import { OpenTimes } from "../components/practice/OpenTimes";
import { RunView } from "../components/practice/RunView";
import { Lessons } from "../components/practice/Lessons";
import { BookingChart } from "../components/practice/BookingChart";
import { ReportCard, GoLive } from "../components/practice/DrivingTest";
import { useReveal } from "../components/practice/useReveal";
import { OvernightButton, useNightly } from "../components/results/Overnight";

const OvernightPractice = () => {
  const [s, load] = useNightly();
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 rounded-3xl border border-slate-200/80 bg-white p-5" data-testid="practice-overnight">
      <p className="text-sm text-slate-600">Practice on look-alikes of your hardest real calls. This also runs by itself around 2am.</p>
      <OvernightButton s={s} onStarted={load} />
    </div>
  );
};

const Action = ({ onClick, busy, testId, icon: Icon, children }) => (
  <button type="button" onClick={onClick} disabled={busy} data-testid={testId}
    className="inline-flex h-11 items-center gap-2 rounded-full bg-teal-700 px-6 text-sm font-semibold text-white hover:bg-teal-800 disabled:cursor-not-allowed disabled:bg-slate-300">
    {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Icon className="h-4 w-4" />} {children}
  </button>
);

const NextStep = ({ s, busy, start }) => {
  if (s.running) return null;
  if (s.practice_more) return <Action onClick={() => start("/practice/focus")} busy={busy} testId="practice-more-button" icon={RotateCcw}>Practice more</Action>;
  if (s.can_test) return <Action onClick={() => start("/practice/test")} busy={busy} testId="start-driving-test-button" icon={GraduationCap}>Take the driving test</Action>;
  if (s.next_round <= 3) return <Action onClick={() => start("/practice/rounds")} busy={busy} testId="start-round-button" icon={Play}>Start round {s.next_round}</Action>;
  return null;
};

export default function Practice() {
  const { user, logout } = useAuth();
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
  if (!s) return <div data-testid="practice-loading" className="flex min-h-screen items-center justify-center bg-page"><Loader2 className="h-6 w-6 animate-spin text-slate-400" /></div>;
  const lastTest = [...s.runs].reverse().find((r) => r.kind === "test" && r.status === "done");
  return (
    <div data-testid="practice-page" className="min-h-screen bg-page">
      <AppHeader nav email={user?.email} onLogout={async () => { await logout(); navigate("/", { replace: true }); }} />
      <main className="mx-auto max-w-6xl space-y-6 px-4 pb-24 pt-6 md:px-8 md:pt-10">
        <button type="button" onClick={() => navigate("/card")} data-testid="back-to-card" className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-500 hover:text-slate-800"><ArrowLeft className="h-4 w-4" /> Business card</button>
        <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <h1 data-testid="practice-title" className="font-display text-4xl font-bold tracking-tight text-slate-900 sm:text-5xl">{s.assistant_name}'s first day</h1>
            <p className="mt-2 max-w-xl text-base text-slate-600">{s.assistant_name} practises text chats with pretend customers for {s.business_name}, using only your card. Nobody real is contacted.</p>
          </div>
          <GoLive golive={s.golive} />
        </div>
        {!s.card_confirmed ? (
          <div data-testid="confirm-card-first" className="rounded-3xl border border-amber-200 bg-amber-50 p-6">
            <p className="font-semibold text-amber-900">Confirm your card first</p>
            <button type="button" onClick={() => navigate("/card")} data-testid="confirm-card-first-link" className="mt-3 text-sm font-semibold text-amber-900 underline">Go to your card</button>
          </div>
        ) : <div className="flex flex-wrap items-center gap-3"><NextStep s={s} busy={busy} start={start} /></div>}
        <OpenTimes ot={s.open_times} />
        <BookingChart chart={s.chart} />
        <OvernightPractice />
        <Lessons lessons={s.lessons} onLessons={(lessons) => setS((p) => ({ ...p, lessons }))} />
        {lastTest && <ReportCard run={lastTest} />}
        {[...s.runs].reverse().map((r) => (
          <RunView key={r.run_id} run={r} shown={shown} assistantName={s.assistant_name} onFastForward={(id) => setFf((p) => ({ ...p, [id]: true }))} />
        ))}
      </main>
    </div>
  );
}
