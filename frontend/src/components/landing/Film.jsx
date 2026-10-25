import { useEffect, useState } from "react";
import { useInView, reducedMotion } from "./Reveal";

const SCENE_MS = 6000;
const SCENES = ["Teach", "Practice", "Driving test", "Go Live"];
const TAG = { Website: "bg-[rgb(122,164,184)]/15 text-[rgb(62,104,124)]", "Call 1": "bg-[rgb(241,184,140)]/25 text-[rgb(150,84,36)]", You: "bg-[rgb(181,192,199)]/30 text-[rgb(80,87,97)]" };
const EX_FACTS = [["Drain cleaning", "$149", "Website"], ["Diagnostic visit", "$89", "Call 1"], ["Hours", "Mon–Sat 7am–6pm", "Website"], ["Service area", "Within 20 miles", "Call 1"], ["Emergency call-out", "24/7, $150 extra", "You"]];
const EX_CHAT = [["customer", "How much to clear a slow kitchen drain?"], ["assistant", "Drain cleaning is $149 flat. I can get someone out Tuesday at 9am or 1pm."], ["customer", "Tuesday 9 works."], ["assistant", "Booked for Tuesday 9am. You'll get a text confirmation."]];
const STEP_NAMES = ["Opener + AI disclosure", "Understanding the need", "Handling objections", "Offering open times", "Booking"];

const Mono = ({ children, className = "" }) => <span className={`font-mono text-[10px] uppercase tracking-[0.08em] ${className}`}>{children}</span>;
const Example = () => <Mono className="rounded border border-[rgb(222,226,230)] px-1.5 py-0.5 text-[rgb(99,109,122)]">Example</Mono>;
const show = (on) => `transition-[opacity,transform] duration-500 ease-out ${on ? "opacity-100 translate-y-0" : "opacity-0 translate-y-1"}`;

const Teach = ({ t, f }) => {
  const facts = f?.facts?.length ? f.facts.map((x) => [x.label, x.value, x.tag]) : EX_FACTS;
  const n = facts.filter((_, i) => t > 500 + i * 650).length;
  const total = f?.fact_count || facts.length;
  return (
    <div className="flex h-full flex-col">
      <div className="flex items-center justify-between"><Mono className="text-[rgb(99,109,122)]">Business card</Mono>{!f?.facts?.length && <Example />}</div>
      <p className="mt-3 text-[22px] font-medium tracking-[-0.02em] text-[rgb(17,17,18)] sm:text-[26px]" data-testid="film-teach-count">Ava knows {Math.round((total * n) / facts.length)} facts</p>
      <ul className="mt-5 divide-y divide-[rgb(232,235,237)] rounded-lg border border-[rgb(232,235,237)]">
        {facts.map(([label, value, tag], i) => (
          <li key={label} className={`flex items-center justify-between gap-3 px-4 py-3 ${show(i < n)}`}>
            <span className="min-w-0 truncate text-[14px] text-[rgb(80,87,97)]">{label}</span>
            <span className="flex min-w-0 items-center gap-3"><span className="truncate text-[14px] text-[rgb(17,17,18)]">{value}</span><Mono className={`shrink-0 rounded px-1.5 py-0.5 ${TAG[tag] || TAG.Website}`}>{tag}</Mono></span>
          </li>
        ))}
      </ul>
    </div>
  );
};

const Dots = () => <span className="inline-flex gap-1 rounded-2xl bg-white px-3 py-2.5">{[0, 1, 2].map((i) => <span key={i} className="lp-dot h-1.5 w-1.5 rounded-full bg-[rgb(168,168,174)]" style={{ animationDelay: `${i * 160}ms` }} />)}</span>;

const Practice = ({ t, f }) => {
  const chat = f?.chat;
  const msgs = chat ? chat.messages.map((m) => [m.role, m.text]) : EX_CHAT;
  const each = 3600 / msgs.length;
  const shown = msgs.filter((_, i) => t > 300 + i * each + each * 0.45).length;
  const typing = shown < msgs.length && t > 300;
  const steps = chat ? ["opener", "need", "objection", "times", "booking"].map((k) => chat.steps[k] !== false) : [true, true, true, true, true];
  return (
    <div className="grid h-full grid-cols-1 gap-4 sm:grid-cols-[1fr_200px]">
      <div className="flex min-h-0 flex-col rounded-lg bg-[rgb(241,244,244)] p-4">
        <div className="flex items-center justify-between"><Mono className="text-[rgb(99,109,122)]">{chat ? `${chat.customer} · ${chat.type}` : "Pretend customer"}</Mono>{!chat && <Example />}</div>
        <div className="mt-3 flex min-h-0 flex-1 flex-col justify-end gap-2 overflow-hidden">
          {msgs.slice(0, shown).map(([role, text], i) => (
            <p key={i} className={`max-w-[85%] rounded-2xl px-3.5 py-2 text-[13px] leading-snug ${role === "assistant" ? "self-end bg-[rgb(17,17,18)] text-white" : "self-start bg-white text-[rgb(17,17,18)]"}`}>{text}</p>
          ))}
          {typing && <div className={msgs[shown][0] === "assistant" ? "self-end" : "self-start"}><Dots /></div>}
        </div>
      </div>
      <div className="hidden flex-col gap-2.5 sm:flex">
        <Mono className="text-[rgb(99,109,122)]">Score</Mono>
        {STEP_NAMES.map((s, i) => (
          <div key={s} className="flex items-center gap-2 text-[12px]">
            <span className={`h-2 w-2 shrink-0 rounded-full transition-colors duration-300 ${t > 4000 + i * 250 ? (steps[i] ? "bg-[rgb(122,164,184)]" : "bg-[rgb(216,129,62)]") : "bg-[rgb(222,226,230)]"}`} />
            <span className={t > 4000 + i * 250 ? "text-[rgb(17,17,18)]" : "text-[rgb(168,168,174)]"}>{s}</span>
          </div>
        ))}
        {(f?.mistake || !chat) && (
          <p className={`mt-2 rounded-md bg-red-50 px-2.5 py-2 text-[11px] leading-snug text-red-700 ${show(t > 5000)}`} data-testid="film-mistake">
            <Mono className="block text-red-700">Mistake caught</Mono>{f?.mistake || "Quoted a price that isn't on the card"}
          </p>
        )}
      </div>
    </div>
  );
};

const Test = ({ t, f }) => {
  const r = f?.test;
  const k = Math.min(1, t / 2600);
  const rows = r ? [["Booked", `${Math.round(r.booked * k)}/${r.total}`], ["Facts correct", `${Math.round(r.facts_correct * k)}%`], ["Disclosure said", `${Math.round(r.disclosure_said * k)}%`], ['"Stop" honoured', `${Math.round(r.stop_honoured * k)}%`]]
    : [["Booked", `${Math.round(8 * k)}/10`], ["Facts correct", `${Math.round(100 * k)}%`], ["Disclosure said", `${Math.round(100 * k)}%`], ['"Stop" honoured', `${Math.round(100 * k)}%`]];
  const passed = r ? r.passed : true;
  return (
    <div className="relative flex h-full flex-col">
      <div className="flex items-center justify-between"><Mono className="text-[rgb(99,109,122)]">Driving test · 10 pretend customers</Mono>{!r && <Example />}</div>
      <div className="mt-5 grid grid-cols-2 gap-3">
        {rows.map(([l, v]) => (
          <div key={l} className="rounded-lg border border-[rgb(232,235,237)] p-4">
            <p className="text-[12px] text-[rgb(99,109,122)]">{l}</p>
            <p className="mt-1 text-[28px] font-medium tabular-nums tracking-[-0.03em] text-[rgb(17,17,18)] sm:text-[34px]">{v}</p>
          </div>
        ))}
      </div>
      <span data-testid="film-pass-stamp" className={`mt-6 self-end rotate-[-6deg] rounded-md border-2 px-4 py-1.5 font-mono text-[20px] font-medium tracking-[0.1em] transition-[opacity,transform] duration-300 ease-out sm:text-[26px] ${passed ? "border-[rgb(122,164,184)] text-[rgb(62,104,124)]" : "border-[rgb(216,129,62)] text-[rgb(216,129,62)]"} ${t > 3200 ? "scale-100 opacity-100" : "scale-110 opacity-0"}`}>{passed ? "PASS" : "FAIL"}</span>
    </div>
  );
};

const GoLive = ({ t }) => {
  const rows = [["Calling Sarah now…", "In progress", "bg-[rgb(181,192,199)]/30 text-[rgb(80,87,97)]", 0], ["Booked Tue 9am", "Booked", "bg-[rgb(122,164,184)]/15 text-[rgb(62,104,124)]", 2000], ["Paid $89", "Paid", "bg-[rgb(241,184,140)]/25 text-[rgb(150,84,36)]", 3600]];
  return (
    <div className="flex h-full flex-col">
      <div className="flex items-center justify-between"><Mono className="text-[rgb(99,109,122)]">Go Live · real calls</Mono><Example /></div>
      <div className="mt-5 space-y-3">
        {rows.map(([text, pill, cls, at]) => (
          <div key={text} className={`flex items-center justify-between rounded-lg border border-[rgb(232,235,237)] px-4 py-4 ${show(t > at)}`}>
            <span className="flex items-center gap-3 text-[15px] text-[rgb(17,17,18)] sm:text-[17px]">{at === 0 && <span className="lp-dot h-2 w-2 rounded-full bg-[rgb(216,129,62)]" />}{text}</span>
            <Mono className={`rounded px-2 py-1 ${cls}`}>{pill}</Mono>
          </div>
        ))}
      </div>
    </div>
  );
};

const VIEWS = [Teach, Practice, Test, GoLive];

export const ProductFilm = ({ preview }) => {
  const [ref, inView] = useInView(false, 0.25);
  const [scene, setScene] = useState(0);
  const [t, setT] = useState(reducedMotion() ? 99999 : 0);
  const still = reducedMotion();
  useEffect(() => {
    if (still || !inView) return undefined;
    const id = setInterval(() => setT((x) => {
      if (x + 100 < SCENE_MS) return x + 100;
      setScene((s) => (s + 1) % 4);
      return 0;
    }), 100);
    return () => clearInterval(id);
  }, [inView, still]);
  const f = { ...(preview?.film || {}), test: preview?.practice?.test };
  const biz = preview?.business_name || "Your business";
  const jump = (i) => { setScene(i); setT(still ? 99999 : 0); };
  return (
    <div ref={ref} className="relative" data-testid="product-film">
      <div aria-hidden className="lp-glow pointer-events-none absolute -inset-x-10 -top-10 bottom-0 rounded-[48px] opacity-60 blur-3xl"
        style={{ background: "radial-gradient(40% 50% at 30% 40%, rgba(241,184,140,0.35), transparent 70%), radial-gradient(40% 50% at 70% 60%, rgba(122,164,184,0.35), transparent 70%)" }} />
      <div className="relative overflow-hidden rounded-xl border border-white/10 bg-white">
        <div className="flex h-10 items-center gap-2 border-b border-[rgb(232,235,237)] bg-[rgb(248,248,248)] px-4">
          {SCENES.map((s, i) => <span key={s} className={`rounded px-2 py-0.5 text-[12px] transition-colors duration-300 ${i === scene ? "bg-white text-[rgb(17,17,18)] ring-1 ring-[rgb(232,235,237)]" : "text-[rgb(168,168,174)]"}`}>{i + 1}. {s}</span>)}
        </div>
        <div className="relative flex h-[400px] sm:h-[440px] lg:h-[480px]">
          <aside className="hidden w-[200px] shrink-0 border-r border-[rgb(232,235,237)] bg-[rgb(248,248,248)] p-4 lg:block" aria-hidden>
            <p className="px-2 text-[14px] font-medium tracking-[-0.02em] text-[rgb(17,17,18)]">{biz}</p>
            <ul className="mt-5 space-y-1">
              {["Card", "Practice", "Driving test", "Go Live", "Results"].map((n, i) => (
                <li key={n} className={`rounded-md px-2 py-1.5 text-[13px] transition-colors duration-300 ${i === scene ? "bg-white text-[rgb(17,17,18)] ring-1 ring-[rgb(232,235,237)]" : "text-[rgb(99,109,122)]"}`}>{n}</li>
              ))}
            </ul>
          </aside>
          <div className="relative min-w-0 flex-1">
          {VIEWS.map((V, i) => (
            <div key={i} aria-hidden={i !== scene} className={`absolute inset-0 p-5 transition-opacity duration-700 ease-out sm:p-8 lg:p-10 ${i === scene ? "opacity-100" : "pointer-events-none opacity-0"}`} data-testid={`film-scene-${i}`}>
              <V t={i === scene ? t : 0} f={f} />
            </div>
          ))}
          </div>
        </div>
      </div>
      <div className="relative mt-5 flex justify-center gap-2" data-testid="film-indicator">
        {SCENES.map((s, i) => <button key={s} type="button" aria-label={s} onClick={() => jump(i)} data-testid={`film-dot-${i}`} className={`h-1.5 rounded-full transition-[width,background-color] duration-300 ${i === scene ? "w-6 bg-white" : "w-1.5 bg-white/30 hover:bg-white/50"}`} />)}
      </div>
    </div>
  );
};
