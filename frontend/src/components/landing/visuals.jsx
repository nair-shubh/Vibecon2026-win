import { Lock, LockOpen, PhoneIncoming } from "lucide-react";
import { Mono, Example, TAGS, fade, useLoop, Phone, Bubble, Dots } from "./kit";
import { NAMES, useRotatingName } from "./RotatingName";

const EX_FACTS = [{ label: "Drain cleaning", value: "$149", tag: "Website" }, { label: "Diagnostic visit", value: "$89", tag: "Call 1" }, { label: "Hours", value: "Mon–Sat 7am–6pm", tag: "Website" }, { label: "Service area", value: "Within 20 miles", tag: "Call 1" }];
const EX_PERSONAS = ["Price shopper", "Wants a weekend", "Upset about last visit", "Asks something not on your card"];

const TeachPhone = ({ t, name }) => {
  const ringing = t < 2600;
  return (
    <Phone dark className="origin-bottom-right scale-[0.62]">
      {ringing ? (
        <div className="flex h-full flex-col items-center pt-24 text-center">
          <span className="grid h-16 w-16 place-items-center rounded-full bg-white/10"><PhoneIncoming className="h-7 w-7" /></span>
          <p className="mt-5 text-[22px] font-medium tracking-[-0.02em]" data-testid="teach-phone-name">{name} · Booked</p>
          <p className="mt-1 text-[13px] text-white/60">Teaching call</p>
          <div className="mt-auto mb-16 flex gap-16"><span className="h-14 w-14 rounded-full bg-[rgb(216,129,62)]" /><span className="lp-dot h-14 w-14 rounded-full bg-[rgb(122,164,184)]" /></div>
        </div>
      ) : (
        <div className="flex h-full flex-col gap-2 px-4 pb-6 pt-12">
          <Mono className="text-white/50">Live transcript</Mono>
          <Bubble dark on={t > 2700}>Quick one: do you charge extra for weekend visits?</Bubble>
          <Bubble dark me on={t > 4000}>Yes, $50 on Saturdays.</Bubble>
          <Bubble dark on={t > 5200}>Got it. Adding that to your card.</Bubble>
        </div>
      )}
    </Phone>
  );
};

export const TeachStage = ({ data }) => {
  const [ref, t] = useLoop(8000);
  const ni = useRotatingName(8000);
  const facts = data?.film?.facts?.length ? data.film.facts.slice(0, 4) : EX_FACTS;
  const at = (i) => 500 + i * 1100;
  return (
    <div ref={ref} className="relative w-full max-w-[640px]" data-testid="visual-learn">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <div className="overflow-hidden rounded-lg border border-[rgb(222,226,230)] bg-white">
          <div className="flex items-center gap-1.5 border-b border-[rgb(232,235,237)] px-3 py-2">
            {[0, 1, 2].map((i) => <span key={i} className="h-2 w-2 rounded-full bg-[rgb(222,226,230)]" />)}
            <span className="ml-2 truncate rounded bg-[rgb(241,244,244)] px-2 py-0.5 font-mono text-[10px] text-[rgb(99,109,122)]">{(data?.business_name || "your-business").toLowerCase().replace(/[^a-z]/g, "")}.com</span>
          </div>
          <div className="space-y-2.5 p-4">
            <div className="h-3 w-2/3 rounded bg-[rgb(232,235,237)]" />
            {facts.map((f, i) => (
              <p key={f.label} className={`rounded px-1.5 py-1 text-[11px] transition-colors duration-500 ${t > at(i) ? "bg-[rgb(241,184,140)]/30 text-[rgb(17,17,18)]" : "text-[rgb(168,168,174)]"}`}>{f.label}: {f.value}</p>
            ))}
            <div className="h-2 w-full rounded bg-[rgb(241,244,244)]" /><div className="h-2 w-4/5 rounded bg-[rgb(241,244,244)]" />
          </div>
        </div>
        <div className="rounded-lg border border-[rgb(222,226,230)] bg-white p-4">
          <div className="flex items-center justify-between"><Mono className="text-[rgb(99,109,122)]">Business card</Mono>{!data?.film?.facts?.length && <Example />}</div>
          <ul className="mt-3 space-y-2">
            {facts.map((f, i) => (
              <li key={f.label} className={`flex items-center justify-between gap-2 rounded-md bg-[rgb(248,248,248)] px-2.5 py-2 text-[11px] ${fade(t > at(i) + 450, true)}`}>
                <span className="min-w-0 truncate text-[rgb(17,17,18)]">{f.value}</span>
                <Mono className={`shrink-0 rounded px-1 py-px text-[9px] ${TAGS[f.tag] || TAGS.Website}`}>{f.tag}</Mono>
              </li>
            ))}
          </ul>
        </div>
      </div>
      <div className="pointer-events-none absolute -bottom-16 -right-4 hidden h-[340px] w-[170px] sm:block" data-testid="visual-teach-call">
        <div className="absolute bottom-0 right-0"><TeachPhone t={t} name={NAMES[ni]} /></div>
      </div>
      <div className="mt-3 flex justify-end sm:hidden"><Example /></div>
    </div>
  );
};

export const Simulator = ({ data }) => {
  const [ref, t] = useLoop(9000);
  const personas = data?.film?.personas?.length ? data.film.personas.slice(0, 4) : EX_PERSONAS;
  const msgs = data?.film?.chat?.messages?.slice(1, 4) || [{ role: "customer", text: "How much to clear a drain?" }, { role: "assistant", text: "Drain cleaning is $149. Tuesday 9am or 1pm?" }, { role: "customer", text: "Tuesday 9 works." }];
  const turn = Math.floor(t / 2250) % personas.length;
  return (
    <div ref={ref} className="dot-grid-light relative w-full max-w-[560px] rounded-xl border border-[rgb(222,226,230)] bg-white p-5" data-testid="visual-simulator">
      <div className="flex items-center justify-between"><Mono className="text-[rgb(99,109,122)]">Simulator · no real calls</Mono>{!data?.film?.personas?.length && <Example />}</div>
      <div className="mt-4 flex flex-wrap gap-2">
        {personas.map((p, i) => <span key={p} className={`rounded-md border px-2.5 py-1 text-[12px] transition-colors duration-300 ${i === turn ? "border-[rgb(17,17,18)] bg-[rgb(17,17,18)] text-white" : "border-[rgb(222,226,230)] bg-white text-[rgb(80,87,97)]"}`}>{p}</span>)}
      </div>
      <div className="mt-5 flex min-h-[170px] flex-col gap-2 rounded-lg bg-[rgb(241,244,244)]/80 p-3">
        {msgs.map((m, i) => <Bubble key={i} me={m.role === "assistant"} on={t % 4500 > 400 + i * 1000}>{m.text}</Bubble>)}
        {t % 4500 < 400 + msgs.length * 1000 && <div className="self-start"><Dots /></div>}
      </div>
      <p className={`mt-3 rounded-md bg-red-50 px-3 py-2 text-[12px] text-red-700 ${fade(t > 6000)}`} data-testid="visual-mistake">
        <Mono className="mr-1.5 text-red-700">Mistake caught → fixed</Mono>{data?.film?.mistake || "Quoted a price that isn't on the card."}
      </p>
    </div>
  );
};

export const TestUnlock = ({ data }) => {
  const [ref, t] = useLoop(7000);
  const r = data?.practice?.test || { booked: 8, total: 10, facts_correct: 100, disclosure_said: 100, stop_honoured: 100, passed: true };
  const open = t > 3200;
  return (
    <div ref={ref} className="w-full max-w-[520px]" data-testid="visual-test">
      <div className="relative rounded-xl border border-[rgb(222,226,230)] bg-white p-6 sm:p-8">
        <div className="flex items-center justify-between"><Mono className="text-[rgb(99,109,122)]">Driving test report</Mono>{!data?.practice?.test && <Example />}</div>
        <p className="mt-4 text-[56px] font-medium leading-none tracking-[-0.04em] text-[rgb(17,17,18)] sm:text-[72px]">{r.booked}/{r.total}<span className="ml-2 text-[18px] tracking-normal text-[rgb(99,109,122)]">booked</span></p>
        <div className="mt-6 grid grid-cols-3 gap-px overflow-hidden rounded-lg bg-[rgb(232,235,237)]">
          {[["Facts", r.facts_correct], ["Disclosure", r.disclosure_said], ["Stop", r.stop_honoured]].map(([l, v]) => (
            <div key={l} className="bg-white p-3"><p className="text-[11px] text-[rgb(99,109,122)]">{l}</p><p className="text-[22px] font-medium tracking-[-0.03em] text-[rgb(17,17,18)]">{v}%</p></div>
          ))}
        </div>
        <span className={`absolute right-6 top-14 rotate-[-8deg] rounded-md border-2 px-3 py-1 font-mono text-[22px] tracking-[0.1em] transition-[opacity,transform] duration-300 ease-out ${r.passed ? "border-[rgb(122,164,184)] text-[rgb(62,104,124)]" : "border-[rgb(216,129,62)] text-[rgb(216,129,62)]"} ${t > 1800 ? "scale-100 opacity-100" : "scale-110 opacity-0"}`}>{r.passed ? "PASS" : "FAIL"}</span>
      </div>
      <div className={`mt-3 flex items-center gap-3 rounded-xl border px-5 py-4 transition-colors duration-500 ${open ? "border-[rgb(17,17,18)] bg-[rgb(17,17,18)] text-white" : "border-[rgb(222,226,230)] bg-white text-[rgb(99,109,122)]"}`} data-testid="visual-unlock">
        {open ? <LockOpen className="h-5 w-5" /> : <Lock className="h-5 w-5" />}
        <span className="text-[15px]">{open ? "Go Live unlocked" : "Go Live locked until she passes"}</span>
      </div>
    </div>
  );
};

const Note = ({ on, title, body, children }) => (
  <div className={`rounded-2xl border border-[rgb(222,226,230)] bg-white/90 p-4 backdrop-blur ${fade(on)}`}>
    <div className="flex items-center justify-between"><Mono className="text-[rgb(99,109,122)]">{title}</Mono><span className="text-[11px] text-[rgb(168,168,174)]">now</span></div>
    <p className="mt-1 text-[14px] text-[rgb(17,17,18)]">{body}</p>
    {children}
  </div>
);

export const GoLiveStage = () => {
  const [ref, t] = useLoop(7500);
  const paid = t > 4400;
  return (
    <div ref={ref} className="w-full max-w-[420px] space-y-3" data-testid="visual-golive">
      <div className="flex justify-end"><Example /></div>
      <Note on title="Go Live" body="Calling Sarah now…"><span className="lp-dot mt-2 inline-block h-2 w-2 rounded-full bg-[rgb(216,129,62)]" /></Note>
      <Note on={t > 1800} title="Booking confirmed" body="Sarah K. · Drain cleaning · Tue 9am" />
      <Note on={t > 3000} title="Email · Mike's Plumbing" body="Your deposit for Tuesday">
        <span className={`mt-3 inline-flex h-9 items-center rounded-md px-4 text-[13px] font-medium transition-colors duration-300 ${paid ? "bg-[rgb(122,164,184)]/20 text-[rgb(62,104,124)]" : "bg-[rgb(17,17,18)] text-white"}`} data-testid="visual-paid">{paid ? "Paid $89" : "Pay $89 deposit"}</span>
      </Note>
    </div>
  );
};

export const CustomerCall = ({ data }) => {
  const [ref, t] = useLoop(10000);
  const biz = data?.business_name || "Mike's Plumbing";
  return (
    <div ref={ref} className="relative" data-testid="visual-customer-call">
      <Phone dark>
        {t < 2200 ? (
          <div className="flex h-full flex-col items-center pt-24 text-center">
            <p className="text-[13px] text-white/60">Incoming call</p>
            <p className="mt-2 text-[24px] font-medium tracking-[-0.02em]">{biz}</p>
            <div className="mt-auto mb-16 flex gap-16"><span className="h-14 w-14 rounded-full bg-[rgb(216,129,62)]" /><span className="lp-dot h-14 w-14 rounded-full bg-[rgb(122,164,184)]" /></div>
          </div>
        ) : (
          <div className="flex h-full flex-col gap-2 px-4 pb-6 pt-12">
            <div className="flex items-center justify-between"><Mono className="text-white/50">On call · 0:{String(Math.floor((t - 2200) / 1000)).padStart(2, "0")}</Mono><Example dark /></div>
            <Bubble dark on={t > 2400}>Hi, this is Ava, an AI assistant for {biz}. This call is recorded.</Bubble>
            <Bubble dark me on={t > 3800}>Oh hi, I asked about my leaking sink.</Bubble>
            <Bubble dark on={t > 5200}>Leak repair starts at $129. Tuesday 9am or 1pm?</Bubble>
            <Bubble dark me on={t > 6600}>9am please.</Bubble>
            <div className={`mt-auto rounded-2xl bg-white/10 p-3 ${fade(t > 7800)}`}>
              <Mono className="text-white/50">Booked</Mono><p className="text-[13px]">Tue 9am · Leak repair</p>
            </div>
          </div>
        )}
      </Phone>
    </div>
  );
};
