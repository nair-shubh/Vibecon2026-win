import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Loader2 } from "lucide-react";
import { toast } from "sonner";
import { api, errMsg } from "../lib/api";
import { AppShell, PageHeader, PageSkeleton } from "../components/app/AppShell";
import { StudyingView, RunNotices } from "../components/card/StudyProgress";
import { CardGroup, GROUPS } from "../components/card/CardSection";
import { NeedsAnswer } from "../components/card/NeedsAnswer";
import { TeachingCall } from "../components/card/TeachingCall";
import { LooksRight } from "../components/card/Confirm";
import { useNextStep, NextButton } from "../components/app/nextStep";

const POLL_MS = 1500;
const TOPIC = { service_area: "service_area", fees: "fees", hours: "hours", warranty: "warranty" };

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

const groupsFor = (card, sections) => {
  const byId = Object.fromEntries(sections.map((s) => [s.id, s]));
  const applies = card.business_kind?.applies || {};
  const used = new Set(GROUPS.flatMap(([, ids]) => ids));
  const extra = sections.filter((s) => !used.has(s.id)).map((s) => s.id);
  return GROUPS.map(([title, ids], i) => [title, i === 4 ? [...ids, ...extra] : ids])
    .map(([title, ids]) => [title, ids.filter((id) => byId[id]).map((id) => ({ section: byId[id], facts: card.facts.filter((f) => f.section === id) }))
      .filter((p) => p.facts.length || applies[TOPIC[p.section.id]] !== false)])
    .filter(([, parts]) => parts.length);
};

export default function BusinessCard() {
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
  const { step, refresh } = useNextStep(data ? { cardConfirmed: !!data.card.confirmed_at } : null);

  if (!data) return <PageSkeleton testId="card-loading" />;
  const { card, sections, business } = data;
  return (
    <AppShell testId="card-page">
      {run?.active ? <StudyingView run={run} assistantName={business.assistant_name} /> : (
        <>
          <PageHeader testId="card-title" title={business.business_name} sub={`Everything ${business.assistant_name} will tell customers. Fix what's wrong and answer what's open.`}>
            {step?.key === "card" ? <LooksRight card={card} onCard={onCard} onDone={refresh} /> : <NextButton step={step} />}
          </PageHeader>
          <div className="-mt-3 flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-body">
            {card.studied_at && <span data-testid="card-studied-at">Last studied {new Date(card.studied_at).toLocaleString()}</span>}
            <button type="button" onClick={study} disabled={starting} data-testid="study-button" className="inline-flex items-center gap-1.5 underline-offset-4 hover:text-ink hover:underline">
              {starting && <Loader2 className="h-3.5 w-3.5 animate-spin" />} Study my business again
            </button>
          </div>
          <RunNotices run={run} />
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
            <div className="space-y-8 rounded-panel border border-hairline bg-white p-5 sm:p-6 lg:col-span-8" data-testid="card-facts">
              {groupsFor(card, sections).map(([title, parts]) => <CardGroup key={title} title={title} parts={parts} onCard={onCard} />)}
            </div>
            <aside className="space-y-6 lg:sticky lg:top-6 lg:col-span-4 lg:self-start">
              <NeedsAnswer card={card} onCard={onCard} />
              <TeachingCall assistantName={business.assistant_name} onCard={onCard} reloadCard={load} />
            </aside>
          </div>
        </>
      )}
    </AppShell>
  );
}
