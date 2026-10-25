import { createContext, useContext } from "react";
import { Sidebar, Stepper, Hero, Panel } from "../../app/AppShell";
import { CardTiles, GROUPS } from "../../card/CardSection";
import { CallHero } from "../../card/TeachingCall";
import { LiveRound } from "../../practice/LiveRound";
import { ReportCard } from "../../practice/DrivingTest";
import { PeopleList } from "../../golive/PeopleList";
import { Num, LiveCall } from "../../golive/Live";
import { Kpi } from "../../results/Kpi";
import { RateChart } from "../../results/RateChart";

const noop = () => {};
const STEPS = { Card: [["Teach", "current"], ["Practice", "locked"], ["Go Live", "locked"]], Practice: [["Teach", "done"], ["Practice", "current"], ["Go Live", "locked"]], "Go Live": [["Teach", "done"], ["Practice", "done"], ["Go Live", "current"]], Results: [["Teach", "done"], ["Practice", "done"], ["Go Live", "done"]] };

export const EX_CONV = {
  conv_id: "ex", status: "done", customer: { name: "Dana R.", type_label: "Price shopper", wants: "The cheapest way to clear a slow kitchen drain this week." },
  messages: [{ role: "assistant", text: "Hi Dana, this is Ava, an AI assistant for Mike's Plumbing. This chat is recorded." }, { role: "customer", text: "How much to clear a slow kitchen drain?" }, { role: "assistant", text: "Drain cleaning starts at $149. I can do Tuesday 9am or 1pm." }, { role: "customer", text: "Tuesday 9 works." }],
  grade: { outcome: "booked", mistakes: [], steps: Object.fromEntries(["opener", "need", "objection", "times", "booking"].map((k) => [k, { pass: true, reason: "a time was agreed and confirmed." }])) },
};

const PEOPLE = [["Sarah K.", "(415) 555-0142", "Leaking kitchen sink"], ["Marcus T.", "(415) 555-0178", "Water heater quote"], ["Priya N.", "(628) 555-0110", "Slow shower drain"], ["Tom B.", "(650) 555-0199", "Asked for a callback"]];
export const examplePeople = (phase) => PEOPLE.map(([name, phone, note], i) => ({
  person_id: `ex${i}`, name, phone_display: phone, note, consent: true, dnc: false, email: "", is_owner: false,
  status: i === 0 ? (phase === 0 ? "calling" : "booked") : i === 1 && phase === 2 ? "calling" : "waiting",
  booked_label: i === 0 ? "Tue 9am" : undefined, has_recording: false,
}));

// Compact: phone-width render (no sidebar) for small viewports, where the app's own mobile layout applies.
export const Compact = createContext(false);

const Screen = ({ active, business, children }) => useContext(Compact) ? (
  <main className="space-y-4 bg-white p-4 text-left" style={{ width: 390 }}>{children}</main>
) : (
  <div className="flex min-h-[900px] bg-white text-left" style={{ width: 1280 }}>
    <Sidebar embed active={active} business={business} onLogout={noop} />
    <div className="min-w-0 flex-1">
      <div className="space-y-3 px-8 pt-6"><Stepper steps={STEPS[active]} /></div>
      <main className="space-y-6 px-8 pb-16 pt-8">{children}</main>
    </div>
  </div>
);

const tilesFrom = (facts, k) => {
  const shown = facts.slice(0, Math.round(facts.length * k));
  return GROUPS.map(([title, ids]) => [title === "Service area" ? "Area" : title, ids.map((id) => ({ section: { id }, facts: shown.filter((f) => f.section === id) }))]);
};

export const CardScreen = ({ data, t = 1 }) => {
  const a = data?.assistant_name || "Ava";
  const facts = data?.film?.all_facts || [];
  const k = Math.min(1, t);
  const tc = { state: { dial_number: "+16285550123" }, active: false, starting: false, callMe: noop, saveNumber: noop };
  return (
    <Screen active="Card" business={data?.business_name}>
      <Hero title={`Teach ${a} your business`} text={`${a} knows ${Math.round(facts.length * k)} facts. 2 questions left.`}>
        <CallHero tc={tc} assistantName={a} primary />
        <button type="button" className="btn btn-lg btn-outline">Start practice</button>
      </Hero>
      <CardTiles groups={tilesFrom(facts, k)} onCard={noop} />
    </Screen>
  );
};

export const PracticeScreen = ({ data, revealed = 99 }) => {
  const a = data?.assistant_name || "Ava";
  const conv = data?.film?.conv || EX_CONV;
  const run = { run_id: "showcase", kind: "practice", n: 3, status: "done", booked: conv.grade?.outcome === "booked" ? 1 : 0, conversations: [conv] };
  return (
    <Screen active="Practice" business={data?.business_name}>
      <Hero title={`${a} practices with pretend customers`} text="Chats built from your card. Nobody real is contacted.">
        <button type="button" className="btn btn-lg btn-primary">Take the driving test</button>
      </Hero>
      <LiveRound run={run} shown={{ [conv.conv_id]: revealed }} assistantName={a} speed="1x" onSpeed={noop} />
    </Screen>
  );
};

export const TestScreen = ({ data, k = 1 }) => {
  const a = data?.assistant_name || "Ava";
  const r = data?.practice?.test || { booked: 8, total: 10, facts_correct: 100, disclosure_said: 100, stop_honoured: 100, passed: true };
  const tick = (v) => Math.round(v * k);
  const run = { report: { ...r, booked: tick(r.booked), facts_correct: tick(r.facts_correct), disclosure_said: tick(r.disclosure_said), stop_honoured: tick(r.stop_honoured), passed: k >= 1 ? r.passed : false, failed_checks: [] } };
  return (
    <Screen active="Practice" business={data?.business_name}>
      <Hero title={`${a} practices with pretend customers`} text="Pass the driving test to unlock real calls.">
        <button type="button" className="btn btn-lg btn-primary">Go Live</button>
      </Hero>
      <ReportCard run={run} />
      {data?.chart?.points?.length > 1 && <Panel title="Booking rate"><RateChart chart={data.chart} /></Panel>}
    </Screen>
  );
};

export const GoLiveScreen = ({ data, phase = 0 }) => {
  const a = data?.assistant_name || "Ava";
  const people = examplePeople(phase);
  const live = people.find((p) => p.status === "calling");
  return (
    <Screen active="Go Live" business={data?.business_name}>
      <Hero title="Go Live" text={`${a} calls people who agreed, one at a time, and books them in.`}
        aside={<div className="mt-8 flex flex-wrap gap-10"><Num label="People ready" value={phase ? 3 : 4} /><Num label="Booked today" value={phase ? 1 : 0} /><Num label="Money today" value={phase === 2 ? "$89" : "$0"} /></div>}>
        <button type="button" className="btn btn-lg btn-outline">Pause all</button>
      </Hero>
      {live && <LiveCall p={live} />}
      <PeopleList people={people} onChange={noop} />
    </Screen>
  );
};

export const KpiGrid = ({ data, k = 1, className = "grid-cols-4" }) => {
  const s = data?.stats;
  const v = s && s.calls > 0 ? [s.calls, s.booked, s.money.total, s.minutes] : [24, 9, 801, 96];
  return (
    <div className={`grid gap-px overflow-hidden rounded-panel border border-hairline bg-hairline ${className}`}>
      <Kpi label="Calls" value={Math.round(v[0] * k)} /><Kpi label="Booked" value={Math.round(v[1] * k)} />
      <Kpi label="Money collected" value={`$${Math.round(v[2] * k)}`} /><Kpi label="Minutes saved" value={Math.round(v[3] * k)} />
    </div>
  );
};

export const ResultsScreen = ({ data, k = 1 }) => (
  <Screen active="Results" business={data?.business_name}>
    <Hero title="Results" text={`What ${data?.assistant_name || "Ava"}'s calls have done for ${data?.business_name || "your business"}.`} />
    <KpiGrid data={data} k={k} />
    {data?.chart?.points?.length > 1 && <Panel title="Booking rate over time"><RateChart chart={data.chart} /></Panel>}
  </Screen>
);
