import { useEffect, useState } from "react";
import { useInView, reducedMotion } from "./Reveal";
import { AppWindow } from "./showcase/Frames";
import { CardScreen, PracticeScreen, TestScreen, GoLiveScreen } from "./showcase/Screens";

const SCENE_MS = 6500;
const NAMES = ["Teach", "Practice", "Driving test", "Go Live"];

export const sceneProps = (i, ms) => [
  { t: ms / 3200 },
  { revealed: Math.floor(ms / 650) },
  { k: Math.min(1, ms / 2200) },
  { phase: ms < 2200 ? 0 : ms < 4400 ? 1 : 2 },
][i];
export const SCREENS = [CardScreen, PracticeScreen, TestScreen, GoLiveScreen];

export const Tag = ({ children, at = "right-3 top-11" }) => <span className={`pointer-events-none absolute ${at} z-10 rounded border border-[rgb(222,226,230)] bg-white px-1.5 py-0.5 font-mono text-[10px] uppercase tracking-[0.08em] text-[rgb(99,109,122)]`}>{children}</span>;

export const ProductFilm = ({ preview }) => {
  const [ref, inView] = useInView(false, 0.25);
  const still = reducedMotion();
  const [scene, setScene] = useState(0);
  const [ms, setMs] = useState(still ? SCENE_MS : 0);
  useEffect(() => {
    if (still || !inView) return undefined;
    const id = setInterval(() => setMs((x) => {
      if (x + 100 < SCENE_MS) return x + 100;
      setScene((s) => (s + 1) % 4);
      return 0;
    }), 100);
    return () => clearInterval(id);
  }, [inView, still]);
  const jump = (i) => { setScene(i); setMs(still ? SCENE_MS : 0); };
  return (
    <div ref={ref} className="relative" data-testid="product-film">
      <div aria-hidden className="lp-glow pointer-events-none absolute -inset-x-10 -top-10 bottom-0 rounded-[48px] opacity-60 blur-3xl"
        style={{ background: "radial-gradient(40% 50% at 30% 40%, rgba(241,184,140,0.30), transparent 70%), radial-gradient(40% 50% at 70% 60%, rgba(122,164,184,0.30), transparent 70%)" }} />
      <div className="relative">
        {SCREENS.map((S, i) => (
          <div key={i} className={`transition-opacity duration-700 ease-out ${i === scene ? "relative opacity-100" : "pointer-events-none absolute inset-0 opacity-0"}`} data-testid={`film-scene-${i}`}>
            {i === 3 && <Tag>Example</Tag>}
            <AppWindow label={`Booked app: ${NAMES[i]} screen`} height={600} fade={false}>
              <S data={preview} {...sceneProps(i, i === scene ? ms : SCENE_MS)} />
            </AppWindow>
          </div>
        ))}
      </div>
      <div className="relative mt-5 flex justify-center gap-2" data-testid="film-indicator">
        {NAMES.map((s, i) => <button key={s} type="button" aria-label={s} onClick={() => jump(i)} data-testid={`film-dot-${i}`} className={`h-1.5 rounded-full transition-[width,background-color] duration-300 ${i === scene ? "w-6 bg-white" : "w-1.5 bg-white/30 hover:bg-white/50"}`} />)}
      </div>
    </div>
  );
};
