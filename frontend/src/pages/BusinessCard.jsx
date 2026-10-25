import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Loader2, RefreshCw, Settings2 } from "lucide-react";
import { toast } from "sonner";
import { api, errMsg } from "../lib/api";
import { useAuth } from "../context/AuthContext";
import { AppHeader } from "../components/onboarding/Shell";
import { Button } from "../components/ui/button";
import { StudyingView, RunNotices } from "../components/card/StudyProgress";
import { CardSection } from "../components/card/CardSection";
import { ConflictsPanel, MissingPanel } from "../components/card/SidePanels";
import { TeachingCall } from "../components/card/TeachingCall";
import { PleaseConfirmPanel, LooksRight } from "../components/card/Confirm";

const POLL_MS = 1500;

const useStudyPolling = (run, onFinished, setRun) => {
  useEffect(() => {
    if (!run?.active) return;
    const t = setInterval(async () => {
      try {
        const { data } = await api.get("/study/current");
        setRun(data.run);
        if (!data.run?.active) onFinished();
      } catch {
        /* keep polling */
      }
    }, POLL_MS);
    return () => clearInterval(t);
  }, [run?.active, run?.run_id]); // eslint-disable-line react-hooks/exhaustive-deps
};

const CardHeader = ({ business, card, run, onStudy, starting, onEditSetup, onCard }) => (
  <div className="mb-6 flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
    <div className="min-w-0">
      <span className="inline-flex rounded-full border border-teal-200 bg-teal-50 px-3 py-1 text-xs font-semibold text-teal-800">Draft business card</span>
      <h1 data-testid="card-title" className="mt-3 break-words font-display text-3xl font-extrabold tracking-tight text-slate-900 sm:text-4xl">{business.business_name}</h1>
      <p className="mt-2 text-sm text-slate-600 sm:text-base">Everything {business.assistant_name} will know about your business. Fix anything that's wrong, add what's missing.</p>
      {card.studied_at && <p data-testid="card-studied-at" className="mt-1 text-xs text-slate-400">Last studied {new Date(card.studied_at).toLocaleString()}{run?.duration_s ? ` · took ${Math.round(run.duration_s)}s` : ""}</p>}
    </div>
    <div className="flex flex-col gap-2 sm:flex-row sm:items-start">
      <LooksRight card={card} onCard={onCard} />
      <Button variant="ghost" onClick={onEditSetup} data-testid="edit-setup-button" className="h-11 rounded-full font-semibold text-slate-600"><Settings2 className="mr-2 h-4 w-4" />Edit setup</Button>
      <Button onClick={onStudy} disabled={starting} data-testid="study-button" className="lift h-11 rounded-full bg-slate-900 px-6 font-semibold text-white hover:bg-slate-800">
        {starting ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <RefreshCw className="mr-2 h-4 w-4" />} Study my business
      </Button>
    </div>
  </div>
);

export default function BusinessCard() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [data, setData] = useState(null);
  const [run, setRun] = useState(null);
  const [starting, setStarting] = useState(false);

  const load = useCallback(async () => {
    try {
      const { data: d } = await api.get("/card");
      if (!d.business.onboarding_completed_at) return navigate("/onboarding", { replace: true });
      setData(d);
      setRun(d.run);
    } catch (e) {
      toast.error(errMsg(e, "We couldn't load your business card. Please refresh."));
    }
  }, [navigate]);

  useEffect(() => { load(); }, [load]);
  useStudyPolling(run, load, setRun);

  const study = async () => {
    setStarting(true);
    try {
      const { data: r } = await api.post("/study/start");
      setRun(r);
    } catch (e) {
      toast.error(errMsg(e));
    } finally {
      setStarting(false);
    }
  };

  const onCard = (card) => setData((d) => ({ ...d, card }));
  const onLogout = async () => { await logout(); navigate("/", { replace: true }); };

  if (!data)
    return <div data-testid="card-loading" className="flex min-h-screen items-center justify-center bg-page"><Loader2 className="h-6 w-6 animate-spin text-slate-400" /></div>;

  const { card, sections, business } = data;
  return (
    <div data-testid="card-page" className="min-h-screen bg-page">
      <AppHeader nav email={user?.email} onLogout={onLogout} />
      <main className="mx-auto max-w-6xl px-4 pb-20 pt-6 md:px-8 md:pt-10">
        {run?.active ? <StudyingView run={run} assistantName={business.assistant_name} /> : (
          <>
            <CardHeader business={business} card={card} run={run} onStudy={study} starting={starting} onEditSetup={() => navigate("/onboarding?edit=1")} onCard={onCard} />
            <RunNotices run={run} />
            <TeachingCall assistantName={business.assistant_name} onCard={onCard} reloadCard={load} />
            <div className="grid grid-cols-1 gap-6 lg:grid-cols-[minmax(0,1fr)_360px]">
              <aside className="space-y-6 lg:order-2 lg:sticky lg:top-24 lg:self-start">
                <PleaseConfirmPanel items={card.please_confirm || []} onCard={onCard} />
                <ConflictsPanel conflicts={card.conflicts} onCard={onCard} />
                <MissingPanel missing={card.missing} onCard={onCard} />
              </aside>
              <div className="space-y-5 lg:order-1">
                {sections.map((s) => <CardSection key={s.id} section={s} facts={card.facts.filter((f) => f.section === s.id)} onCard={onCard} />)}
              </div>
            </div>
          </>
        )}
      </main>
    </div>
  );
}
