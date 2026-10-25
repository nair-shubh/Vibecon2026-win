import { useEffect, useState } from "react";
import { useInView, reducedMotion } from "./Reveal";

export const Mono = ({ children, className = "" }) => <span className={`font-mono text-[10px] uppercase tracking-[0.08em] ${className}`}>{children}</span>;

// Loop clock (ms) that only runs while in view; static end frame under reduced motion.
export const useLoop = (period, threshold = 0.3) => {
  const [ref, inView] = useInView(false, threshold);
  const still = reducedMotion();
  const [t, setT] = useState(still ? period : 0);
  useEffect(() => {
    if (still || !inView) return undefined;
    const id = setInterval(() => setT((x) => (x + 100) % period), 100);
    return () => clearInterval(id);
  }, [inView, still, period]);
  return [ref, still ? period : t];
};
