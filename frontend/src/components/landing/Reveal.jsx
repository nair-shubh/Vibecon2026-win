import { useEffect, useRef, useState } from "react";

export const useInView = (once = true, threshold = 0.15) => {
  const ref = useRef(null);
  const [inView, setInView] = useState(false);
  useEffect(() => {
    const el = ref.current;
    if (!el || typeof IntersectionObserver === "undefined") return setInView(true);
    const io = new IntersectionObserver(([e]) => {
      if (e.isIntersecting) { setInView(true); if (once) io.disconnect(); } else if (!once) setInView(false);
    }, { threshold });
    io.observe(el);
    return () => io.disconnect();
  }, [once, threshold]);
  return [ref, inView];
};

export const Reveal = ({ as: Tag = "div", className = "", children, ...rest }) => {
  const [ref, inView] = useInView();
  return <Tag ref={ref} className={`lp-reveal ${inView ? "is-in" : ""} ${className}`} {...rest}>{children}</Tag>;
};

export const reducedMotion = () => typeof window !== "undefined" && window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
