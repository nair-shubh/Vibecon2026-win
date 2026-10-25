import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { reducedMotion } from "./Reveal";

export const NAMES = ["Ava", "Sam", "Maya", "Leo", "Jess", "Nora"];

export const useRotatingName = (ms = 2500) => {
  const [i, setI] = useState(0);
  useEffect(() => {
    if (reducedMotion()) return undefined;
    const id = setInterval(() => setI((x) => (x + 1) % NAMES.length), ms);
    return () => clearInterval(id);
  }, [ms]);
  return i;
};

// Slot width animates to each name's measured width so the line never jumps; calm vertical slide + fade.
export const RotatingName = () => {
  const i = useRotatingName();
  const sizer = useRef([]);
  const [widths, setWidths] = useState([]);
  useLayoutEffect(() => {
    const measure = () => setWidths(sizer.current.map((el) => el?.offsetWidth || 0));
    measure();
    document.fonts?.ready.then(measure);
    window.addEventListener("resize", measure);
    return () => window.removeEventListener("resize", measure);
  }, []);
  return (
    <span aria-hidden className="relative inline-block h-[1.08em] overflow-hidden align-bottom transition-[width] duration-500 ease-out" style={widths[i] ? { width: widths[i] } : undefined} data-testid="rotating-name">
      {NAMES.map((n, k) => <span key={`m-${n}`} ref={(el) => { sizer.current[k] = el; }} className="invisible absolute whitespace-nowrap">{n}</span>)}
      <span className={widths[i] ? "invisible" : ""}>{NAMES[i]}</span>
      {widths[i] > 0 && NAMES.map((n, k) => (
        <span key={n} className={`absolute left-0 top-0 whitespace-nowrap transition-[opacity,transform] duration-500 ease-out ${k === i ? "translate-y-0 opacity-100" : k === (i - 1 + NAMES.length) % NAMES.length ? "-translate-y-full opacity-0" : "translate-y-full opacity-0"}`}>{n}</span>
      ))}
    </span>
  );
};
