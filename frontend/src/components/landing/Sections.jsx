import { useEffect, useRef, useState } from "react";
import { Mono } from "./kit";
import { Reveal } from "./Reveal";
import { TeachStage, Simulator, TestUnlock, GoLiveStage, CustomerCall } from "./visuals";
import { LearningChart, Callback, Safety, ResultsKpis, Mistakes } from "./visualsB";

const STEPS = [
  ["01", "Teach", "Ava reads your website and files, then calls you to fill the gaps.", TeachStage],
  ["02", "Practice", "She practises on pretend customers in a simulator. Nobody real is called.", Simulator],
  ["03", "Driving test", "Ten pretend customers. She has to pass before Go Live unlocks.", TestUnlock],
  ["04", "Go Live", "She calls people who agreed, books the job and sends a payment link.", GoLiveStage],
];

const Head = ({ eyebrow, title, center }) => (
  <Reveal className={center ? "flex flex-col items-center text-center" : ""}>
    <Mono className="text-[12px] text-[rgb(99,109,122)]">{eyebrow}</Mono>
    <h2 className="mt-4 max-w-[640px] text-[32px] font-medium leading-[1.08] tracking-[-0.03em] text-[rgb(17,17,18)] md:text-[48px]">{title}</h2>
  </Reveal>
);

export const Story = ({ data }) => {
  const [active, setActive] = useState(0);
  const refs = useRef([]);
  useEffect(() => {
    const io = new IntersectionObserver((es) => es.forEach((e) => e.isIntersecting && setActive(Number(e.target.dataset.i))), { rootMargin: "-45% 0px -45% 0px" });
    refs.current.forEach((el) => el && io.observe(el));
    return () => io.disconnect();
  }, []);
  return (
    <section id="how" data-testid="how-it-works" className="bg-white pt-24 md:pt-32">
      <div className="mx-auto w-full max-w-[1200px] px-5 sm:px-6">
        <Head eyebrow="How it works" title="From your website to a booked job" />
        <div className="mt-10 grid grid-cols-1 gap-10 lg:mt-0 lg:grid-cols-12">
          <div className="lg:col-span-5">
            {STEPS.map(([n, title, text, V], i) => (
              <div key={n} ref={(el) => { refs.current[i] = el; }} data-i={i} className="py-10 lg:flex lg:min-h-[75vh] lg:flex-col lg:justify-center lg:py-0" data-testid={`story-step-${n}`}>
                <Mono className={`text-[12px] transition-colors duration-300 ${active === i ? "text-[rgb(17,17,18)]" : "text-[rgb(168,168,174)]"}`}>Step {n}</Mono>
                <h3 className={`mt-3 text-[28px] font-medium tracking-[-0.03em] transition-colors duration-300 md:text-[36px] ${active === i ? "text-[rgb(17,17,18)]" : "text-[rgb(168,168,174)] lg:text-[rgb(200,203,207)]"}`}>{title}</h3>
                <p className={`mt-3 max-w-[380px] text-[16px] leading-relaxed transition-colors duration-300 ${active === i ? "text-[rgb(80,87,97)]" : "text-[rgb(168,168,174)]"}`}>{text}</p>
                <div className="mt-8 flex justify-center rounded-xl bg-[rgb(241,244,244)] px-4 py-10 lg:hidden"><V data={data} /></div>
              </div>
            ))}
          </div>
          <div className="hidden lg:col-span-7 lg:block">
            <div className="sticky top-[12vh] flex h-[76vh] max-h-[680px] items-center justify-center overflow-hidden rounded-xl bg-[rgb(241,244,244)] p-10" data-testid="story-stage">
              {STEPS.map(([n, , , V], i) => (
                <div key={n} className={`absolute inset-0 flex items-center justify-center p-10 transition-opacity duration-500 ease-out ${active === i ? "opacity-100" : "pointer-events-none opacity-0"}`}>
                  {active === i && <V data={data} />}
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </section>
  );
};

const Tile = ({ className = "", dark, soft, title, text, children, testId }) => (
  <Reveal className={`flex flex-col overflow-hidden rounded-xl p-6 ${dark ? "bg-[rgb(17,17,18)] text-white" : soft ? "bg-[rgb(241,244,244)]" : "border border-[rgb(222,226,230)] bg-white"} ${className}`} data-testid={testId}>
    <h3 className={`text-[20px] font-medium tracking-[-0.02em] ${dark ? "text-white" : "text-[rgb(17,17,18)]"}`}>{title}</h3>
    {text && <p className={`mt-1.5 text-[14px] leading-relaxed ${dark ? "text-white/60" : "text-[rgb(80,87,97)]"}`}>{text}</p>}
    <div className="mt-6 min-h-0 flex-1">{children}</div>
  </Reveal>
);

export const Bento = ({ data }) => (
  <section data-testid="bento" className="bg-white py-24 md:py-32">
    <div className="mx-auto w-full max-w-[1200px] px-5 sm:px-6">
      <Head eyebrow="Everything she does" title="One salesperson, every step covered" />
      <div className="mt-14 grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-4 lg:grid-rows-[260px_260px_auto]">
        <Tile className="md:col-span-2 lg:row-span-2" title="She learns over time" text="Booking rate across practice, tests and real calls. Hover a marker to see the lesson." testId="bento-learning">
          {data?.chart?.points?.length > 1 ? <LearningChart data={data} /> : <p className="text-sm text-[rgb(99,109,122)]">The chart fills in after the first practice round.</p>}
        </Tile>
        <Tile dark className="min-h-[360px] lg:row-span-2" title="Answers callbacks" text="Calling back? Ava picks up and knows your last call." testId="bento-callback"><Callback /></Tile>
        <Tile className="min-h-[220px]" title="Results" testId="bento-results"><ResultsKpis data={data} /></Tile>
        <Tile soft className="min-h-[220px]" title="Every mistake becomes a lesson" testId="bento-mistakes"><Mistakes data={data} /></Tile>
        <Tile soft className="md:col-span-2 lg:col-span-4" title="Safe by design" testId="bento-safety"><Safety /></Tile>
      </div>
    </div>
  </section>
);

export const Split = ({ data }) => (
  <section data-testid="split" className="bg-[rgb(241,244,244)] py-24 md:py-32">
    <div className="mx-auto grid w-full max-w-[1200px] grid-cols-1 items-center gap-14 px-5 sm:px-6 lg:grid-cols-2">
      <Reveal>
        <Mono className="text-[12px] text-[rgb(99,109,122)]">Real calls</Mono>
        <h2 className="mt-4 text-[40px] font-medium leading-[1.02] tracking-[-0.04em] text-[rgb(17,17,18)] md:text-[64px]">Gets better<br />every week</h2>
        <p className="mt-5 max-w-[420px] text-[17px] leading-relaxed text-[rgb(80,87,97)]">Every call is graded. You approve what she learns, and the next call uses it.</p>
      </Reveal>
      <div className="flex justify-center lg:justify-end"><CustomerCall data={data} /></div>
    </div>
  </section>
);
