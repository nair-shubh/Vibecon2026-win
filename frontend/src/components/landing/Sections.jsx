import { useEffect, useRef, useState } from "react";
import { Bot, UserCheck, Clock, Ban, BadgeDollarSign } from "lucide-react";
import { Mono, useLoop } from "./kit";
import { Reveal } from "./Reveal";
import { AppWindow, IPhone } from "./showcase/Frames";
import { ResultsScreen, KpiGrid, Compact, examplePeople } from "./showcase/Screens";
import { SCREENS, sceneProps, Tag } from "./Film";
import { LiveCall } from "../golive/Live";
import { LatestRealCall } from "../results/LatestRealCall";
import { NAMES, useRotatingName } from "./RotatingName";

const STEPS = [
  ["01", "Teach", "Ava reads your website and files, then calls you to fill the gaps.", { x: 240, y: 84, zoom: 1.23, h: 420, fade: false }],
  ["02", "Practice", "She practises on pretend customers in a simulator. Nobody real is called.", { x: 240, y: 312, zoom: 1.23, h: 800 }],
  ["03", "Driving test", "Ten pretend customers. She has to pass before Go Live unlocks.", { x: 240, y: 280, zoom: 1.23, h: 900, fade: false }],
  ["04", "Go Live", "She calls people who agreed, books the job and sends a payment link.", { x: 240, y: 100, zoom: 1.23, h: 700 }],
];

const Head = ({ eyebrow, title }) => (
  <Reveal>
    <Mono className="text-[12px] text-[rgb(99,109,122)]">{eyebrow}</Mono>
    <h2 className="mt-3 max-w-[640px] text-balance text-[32px] font-medium leading-[1.08] tracking-[-0.03em] text-[rgb(17,17,18)] md:text-[48px]">{title}</h2>
  </Reveal>
);

// Phone-width crops: y = logical offset, h = visible height at 390px.
const MOBILE = [{ y: 0, h: 690, fade: false }, { y: 300, h: 1132, fade: false }, { y: 0, h: 760 }, { y: 0, h: 760 }];

const Shot = ({ i, data, focus, mobile }) => {
  const [ref, ms] = useLoop(6500, 0.2);
  const S = SCREENS[i];
  const m = MOBILE[i];
  return (
    <div ref={ref} className="relative w-full">
      {i === 3 && <Tag>Example</Tag>}
      {mobile ? (
        <Compact.Provider value><AppWindow label={`Booked app: ${STEPS[i][1]} screen`} width={390} height={m.h} fade={m.fade ?? true} focus={{ x: 0, y: m.y, zoom: 1 }}><S data={data} {...sceneProps(i, ms)} /></AppWindow></Compact.Provider>
      ) : (
        <AppWindow label={`Booked app: ${STEPS[i][1]} screen`} height={focus.h} focus={focus} fade={focus.fade ?? true}><S data={data} {...sceneProps(i, ms)} /></AppWindow>
      )}
    </div>
  );
};

export const Story = ({ data }) => {
  const [active, setActive] = useState(0);
  const refs = useRef([]);
  useEffect(() => {
    const io = new IntersectionObserver((es) => es.forEach((e) => e.isIntersecting && setActive(Number(e.target.dataset.i))), { rootMargin: "-45% 0px -45% 0px" });
    refs.current.forEach((el) => el && io.observe(el));
    return () => io.disconnect();
  }, []);
  return (
    <section id="how" data-testid="how-it-works" className="scroll-mt-24 bg-white pt-24 md:pt-32">
      <div className="mx-auto w-full max-w-[1200px] px-5 sm:px-6">
        <Head eyebrow="How it works" title="From your website to a booked job" />
        <div className="mt-10 grid grid-cols-1 gap-10 lg:mt-4 lg:grid-cols-12 lg:gap-12">
          <div className="lg:col-span-4">
            {STEPS.map(([n, title, text, focus], i) => (
              <div key={n} ref={(el) => { refs.current[i] = el; }} data-i={i} className="py-8 lg:flex lg:min-h-[80vh] lg:flex-col lg:justify-center lg:py-0" data-testid={`story-step-${n}`}>
                <div className={`transition-opacity duration-300 ${active === i ? "opacity-100" : "lg:opacity-55"}`}>
                  <Mono className="text-[12px] text-[rgb(99,109,122)]">Step {n}</Mono>
                  <h3 className={`mt-3 text-balance text-[28px] tracking-[-0.03em] text-[rgb(17,17,18)] md:text-[34px] ${active === i ? "font-medium" : "font-normal"}`}>{title}</h3>
                  <p className="mt-3 max-w-[340px] text-[16px] leading-relaxed text-[rgb(80,87,97)]">{text}</p>
                </div>
                <div className="mt-6 lg:hidden"><Shot i={i} data={data} focus={focus} mobile /></div>
              </div>
            ))}
          </div>
          <div className="hidden lg:col-span-8 lg:block">
            <div className="sticky top-[max(112px,calc(50vh-230px))]" data-testid="story-stage">
              {STEPS.map(([n, , , focus], i) => (
                <div key={n} className={`transition-opacity duration-500 ease-out ${active === i ? "relative opacity-100" : "pointer-events-none absolute inset-x-0 top-0 opacity-0"}`}>
                  {active === i && <Shot i={i} data={data} focus={focus} />}
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </section>
  );
};

const SAFE = [[Bot, "Always says she's an AI and the call is recorded"], [UserCheck, "Only calls people who agreed"], [Clock, "8am–9pm in their time"], [Ban, '"Stop" means never again'], [BadgeDollarSign, "Never invents a price"]];

const Tile = ({ className = "", dark, soft, title, text, children, testId, flush }) => (
  <Reveal className={`flex flex-col overflow-hidden rounded-xl ${dark ? "bg-[rgb(17,17,18)] text-white" : soft ? "bg-[rgb(241,244,244)]" : "border border-[rgb(222,226,230)] bg-white"} ${className}`} data-testid={testId}>
    <div className="p-6 pb-0">
      <h3 className={`text-balance text-[20px] font-medium tracking-[-0.02em] ${dark ? "text-white" : "text-[rgb(17,17,18)]"}`}>{title}</h3>
      {text && <p className={`mt-1.5 text-[14px] leading-relaxed ${dark ? "text-white/70" : "text-[rgb(80,87,97)]"}`}>{text}</p>}
    </div>
    <div className={`mt-6 min-h-0 flex-1 ${flush ? "" : "px-6 pb-6"}`}>{children}</div>
  </Reveal>
);

const CallbackPhone = () => {
  const n = NAMES[useRotatingName(6000)];
  return (
    <div className="flex justify-center">
      <IPhone width={230} label="An incoming callback answered by the assistant">
        <div className="space-y-4 px-4 pt-16">
          <p className="text-center text-[22px] font-medium tracking-[-0.02em] text-ink" data-testid="callback-name">{n} · Booked</p>
          <LiveCall p={{ name: "Sarah K.", phone: "Calling back" }} />
          <LatestRealCall c={{ call_id: "cb", ended_label: "Tue", person_name: "Sarah K.", outcome: "callback", summary: "Asked about a leaking sink. Wanted to check with her partner first.", has_recording: false }} />
        </div>
      </IPhone>
    </div>
  );
};

const Kpis = ({ data }) => {
  const [ref, ms] = useLoop(9000, 0.2);
  const k = Math.min(1, ms / 1800);
  return (
    <div ref={ref} className="relative px-6 pb-6 pt-8 md:pt-0">
      {!(data?.stats?.calls > 0) && <Tag at="right-6 top-0 md:-top-[3.25rem]">Example</Tag>}
      <div role="img" aria-label="Results numbers"><div aria-hidden className="pointer-events-none select-none"><KpiGrid data={data} k={k} className="grid-cols-2 md:grid-cols-4" /></div></div>
    </div>
  );
};

export const Bento = ({ data }) => {
  const p = data?.practice;
  return (
    <section data-testid="bento" className="bg-white py-24 md:py-32">
      <div className="mx-auto w-full max-w-[1200px] px-5 sm:px-6">
        <Head eyebrow="Everything she does" title="One salesperson, every step covered" />
        <div className="mt-14 grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-12">
          <Tile flush className="md:col-span-2 lg:col-span-8" title="She learns over time" text="Booking rate across practice, the driving test and real calls." testId="bento-learning">
            <div className="-mb-px -mr-px pl-6"><AppWindow label="Booking rate chart from the demo account" chrome={false} height={470} focus={{ x: 240, y: 420, zoom: 1.23 }}><ResultsScreen data={data} /></AppWindow></div>
          </Tile>
          <Tile dark className="lg:col-span-4 lg:row-span-2" title="Answers callbacks" text="Calling back? Ava picks up and knows your last call." testId="bento-callback">
            <CallbackPhone />
          </Tile>
          <Tile soft className="md:col-span-2 lg:col-span-8" title="Every mistake becomes a lesson" testId="bento-mistakes">
            <div className="grid grid-cols-2 gap-6">
              {[[p?.mistakes ?? "–", "mistakes caught in practice"], [p?.lessons_kept ?? "–", "lessons kept"]].map(([n, l]) => (
                <div key={l}><p className="text-[56px] font-medium tabular-nums leading-none tracking-[-0.04em] text-[rgb(17,17,18)]">{n}</p><p className="mt-2 text-[14px] text-[rgb(80,87,97)]">{l}</p></div>
              ))}
            </div>
          </Tile>
          <Tile flush className="md:col-span-2 lg:col-span-12" title="Results you can see" text="Calls, bookings and money, live as Ava works." testId="bento-results"><Kpis data={data} /></Tile>
          <Tile className="md:col-span-2 lg:col-span-12" title="Safe by design" testId="bento-safety">
            <ul className="grid grid-cols-1 gap-4 sm:grid-cols-5" data-testid="visual-safety">
              {SAFE.map(([Icon, text]) => (
                <li key={text} className="flex flex-col gap-3 border-t border-[rgb(222,226,230)] pt-4 sm:border-l sm:border-t-0 sm:pl-4 sm:pt-0">
                  <Icon className="h-5 w-5 text-[rgb(17,17,18)]" strokeWidth={1.5} /><span className="text-[14px] leading-snug text-[rgb(17,17,18)]">{text}</span>
                </li>
              ))}
            </ul>
          </Tile>
        </div>
      </div>
    </section>
  );
};

export const Split = ({ data }) => {
  const [ref, ms] = useLoop(8000, 0.3);
  const done = ms > 3500;
  const sarah = examplePeople(0)[0];
  return (
    <section data-testid="split" className="bg-[rgb(241,244,244)] py-24 md:py-32">
      <div className="mx-auto grid w-full max-w-[1200px] grid-cols-1 items-center gap-14 px-5 sm:px-6 lg:grid-cols-12">
        <Reveal className="lg:col-span-6">
          <Mono className="text-[12px] text-[rgb(99,109,122)]">Real calls</Mono>
          <h2 className="mt-3 text-balance text-[40px] font-medium leading-[1.02] tracking-[-0.04em] text-[rgb(17,17,18)] md:text-[64px]">Gets better every week</h2>
          <p className="mt-4 max-w-[420px] text-[17px] leading-relaxed text-[rgb(80,87,97)]">Every call is graded. You approve what she learns, and the next call uses it.</p>
        </Reveal>
        <div ref={ref} className="flex flex-col items-center gap-3 lg:col-span-6 lg:items-end">
          <span className="rounded border border-[rgb(222,226,230)] bg-white px-1.5 py-0.5 font-mono text-[10px] uppercase tracking-[0.08em] text-[rgb(99,109,122)]">Example</span>
          <IPhone width={300} label="A Go Live call on the owner's phone: calling, then booked">
            <div className="space-y-4 px-4 pt-16">
              <div className={`transition-opacity duration-500 ${done ? "opacity-60" : "opacity-100"}`}><LiveCall p={sarah} /></div>
              <div className={`transition-[opacity,transform] duration-500 ease-out ${done ? "translate-y-0 opacity-100" : "translate-y-2 opacity-0"}`}>
                <LatestRealCall c={{ call_id: "ex", ended_label: "just now", person_name: "Sarah K.", outcome: "booked", summary: "Booked leak repair for Tuesday 9am and sent the $89 deposit link.", has_recording: false }} />
              </div>
            </div>
          </IPhone>
        </div>
      </div>
    </section>
  );
};
