import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Loader2 } from "lucide-react";
import { toast } from "sonner";
import { api, errMsg } from "../lib/api";
import { AppShell, Hero, PageSkeleton } from "../components/app/AppShell";
import { StudyingView, RunNotices } from "../components/card/StudyProgress";
import { CardTiles, GROUPS } from "../components/card/CardSection";
import { NeedsAnswer } from "../components/card/NeedsAnswer";
import { TeachingCall, CallHero, useTeachingCall } from "../components/card/TeachingCall";
import { LooksRight, pulse } from "../components/card/Confirm";
import { useNextStep } from "../components/app/nextStep";

const POLL_MS = 1500;
const TOPIC = { service_area: "service_area", fees: "fees", hours: "hours", warranty: "warranty" };
const TILE = { "Service area": "Area" };

const StudiedPages = ({ run }) => {
  const [open, setOpen] = useState(false);
  const pages = run?.summary?.website?.pages || [];
  if (!pages.length) return null;
  return (
    <span data-testid="studied-pages">
      Studied {pages.length} page{pages.length === 1 ? "" : "s"} ·{" "}
      <button type="button" onClick={() => setOpen((o) => !o)} data-testid="studied-pages-toggle" className="underline-offset-4 hover:text-ink hover:underline">{open ? "Hide details" : "Show details"}</button>
      {open && <ul className="mt-2 space-y-0.5 font-mono text-xs" data-testid="studied-pages-list">{pages.map((u) => <li key={u} className="break-all">{u}</li>)}</ul>}
    </span>
  );
};

const useStudyPolling = (studying, runId, onFinished, setRun, setRestarting) => {
  useEffect(() => {
    if (!studying) return;
    const t = setInterval(async () => {
      try {
        const { data } = await api.get("/study/current");
        setRun(data.run);
        setRestarting(data.restarting);
        if (!data.run?.active && !data.restarting) onFinished();
      } catch {
        /* keep polling */
      }
    }, POLL_MS);
    return () => clearInterval(t);
  }, [studying, runId]); // eslint-disable-line react-hooks/exhaustive-deps
};

const groupsFor = (card, sections) => {
  const byId = Object.fromEntries(sections.map((s) => [s.id, s]));
  const applies = card.business_kind?.applies || {};
  const used = new Set(GROUPS.flatMap(([, ids]) => ids));
  const extra = sections.filter((s) => !used.has(s.id)).map((s) => s.id);
  return GROUPS.map(([title, ids], i) => [TILE[title] || title, i === 4 ? [...ids, ...extra] : ids])
    .map(([title, ids]) => [title, ids.filter((id) => byId[id]).map((id) => ({ section: byId[id], facts: card.facts.filter((f) => f.section === id) }))
      .filter((p) => p.facts.length || applies[TOPIC[p.section.id]] !== false)])
    .filter(([, parts]) => parts.length);
};

const HeroAction = ({ step, card, onCard, refresh, blocking, tc, assistant }) => {
  if (step?.key !== "card") return <CallHero tc={tc} assistantName={assistant} primary />;
  const start = <LooksRight card={card} onCard={onCard} onDone={refresh} label="Start practice" primary={!blocking} />;
  return blocking ? <><CallHero tc={tc} assistantName={assistant} primary />{start}</> : <>{start}<CallHero tc={tc} assistantName={assistant} /></>;
};

export default function BusinessCard() {
  const navigate = useNavigate();
  const [data, setData] = useState(null);
  const [run, setRun] = useState(null);
  const [restarting, setRestarting] = useState(null);
  const [starting, setStarting] = useState(false);

  const load = useCallback(async () => {
    try {
      const { data: d } = await api.get("/card");
      if (!d.business.onboarding_completed_at) return navigate("/onboarding", { replace: true });
      setData(d);
      setRun(d.run);
      setRestarting(d.restarting);
    } catch (e) {
      toast.error(errMsg(e, "We couldn't load your business card. Please refresh."));
    }
  }, [navigate]);

  useEffect(() => { load(); }, [load]);
  useEffect(() => { if (data && window.location.hash === "#questions") setTimeout(pulse, 100); }, [!!data]); // eslint-disable-line react-hooks/exhaustive-deps
  const studying = !!(run?.active || restarting);
  useStudyPolling(studying, run?.run_id, load, setRun, setRestarting);
  const onCard = (card) => setData((d) => ({ ...d, card }));
  // One question list for the card, the call and "Type it instead"; refreshed whenever the card changes or the tab comes back.
  const [qs, setQs] = useState(null);
  const loadQuestions = useCallback(() => api.get("/calls/questions").then(({ data: q }) => setQs(q)).catch(() => {}), []);
  const cardVersion = data?.card?.version;
  const cardOpen = data ? data.card.conflicts.length + (data.card.please_confirm || []).length + data.card.missing.length : null;
  const hasData = !!data;
  useEffect(() => { if (hasData) loadQuestions(); }, [hasData, cardVersion, cardOpen, data?.card?.facts?.length, loadQuestions]);
  useEffect(() => {
    const back = () => { if (document.visibilityState === "visible") { load(); loadQuestions(); } };
    document.addEventListener("visibilitychange", back);
    return () => document.removeEventListener("visibilitychange", back);
  }, [load, loadQuestions]);
  const { step, refresh } = useNextStep(data ? { cardConfirmed: !!data.card.confirmed_at } : null);
  const tc = useTeachingCall(load);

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

  if (!data) return <PageSkeleton testId="card-loading" />;
  const { card, sections, business } = data;
  const a = business.assistant_name;
  const open = qs ? qs.questions.length + (qs.more || 0) : card.conflicts.length + (card.please_confirm || []).length + card.missing.length;
  const blocking = card.conflicts.length + (card.please_confirm || []).length;
  return (
    <AppShell testId="card-page">
      {studying ? <StudyingView run={run} assistantName={a} restarting={restarting} /> : (
        <>
          <Hero testId="card-title" title={`Teach ${a} your business`} text={<span data-testid="card-status-line">{a} knows {card.facts.length} facts. {open} question{open === 1 ? "" : "s"} left.</span>}
            aside={
              <div className="mt-5 flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-body">
                {card.studied_at && <span data-testid="card-studied-at">Studied {new Date(card.studied_at).toLocaleDateString()}</span>}
                <StudiedPages run={run} />
                <button type="button" onClick={study} disabled={starting} data-testid="study-button" className="inline-flex items-center gap-1.5 underline-offset-4 hover:text-ink hover:underline">
                  {starting && <Loader2 className="h-3.5 w-3.5 animate-spin" />} Study my business again
                </button>
                {step?.key === "card" && !blocking && open > 0 && <button type="button" onClick={pulse} className="underline-offset-4 hover:text-ink hover:underline">or answer {open} optional questions</button>}
              </div>
            }>
            <HeroAction step={step} card={card} onCard={onCard} refresh={refresh} blocking={blocking} tc={tc} assistant={a} />
          </Hero>
          <RunNotices run={run} />
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
            <div className="lg:col-span-7"><NeedsAnswer card={card} questions={qs?.questions} more={qs?.more || 0} onCard={onCard} /></div>
            <div className="lg:col-span-5"><TeachingCall tc={tc} assistantName={a} onCard={(c) => { onCard(c); loadQuestions(); }} /></div>
          </div>
          <CardTiles groups={groupsFor(card, sections)} onCard={onCard} />
        </>
      )}
    </AppShell>
  );
}
