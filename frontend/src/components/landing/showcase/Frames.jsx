import { useEffect, useRef, useState } from "react";

// Desktop app window: renders a real app screen at a fixed logical width, scaled crisply to the container.
// focus = {x, y, zoom}: cinematic crop into a region of the screen (logical px).
export const AppWindow = ({ children, width = 1280, height = 760, focus, label, className = "", chrome = true, fade = true }) => {
  const box = useRef(null);
  const [cw, setCw] = useState(0);
  useEffect(() => {
    const el = box.current;
    if (!el) return undefined;
    const ro = new ResizeObserver(([e]) => setCw(e.contentRect.width));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  const zoom = focus?.zoom || 1;
  const s = cw ? (cw / width) * zoom : 0;
  const viewH = height / zoom;
  return (
    <div role="img" aria-label={label} className={`relative overflow-hidden rounded-xl border border-[rgb(222,226,230)] bg-white ${className}`} data-testid="app-window">
      {chrome && (
        <div className="flex h-8 items-center gap-1.5 border-b border-[rgb(232,235,237)] bg-[rgb(248,248,248)] px-3.5" aria-hidden>
          {[0, 1, 2].map((i) => <span key={i} className="h-2.5 w-2.5 rounded-full bg-[rgb(222,226,230)]" />)}
        </div>
      )}
      <div ref={box} aria-hidden className="pointer-events-none relative select-none overflow-hidden" style={{ height: cw ? viewH * (cw / width) * zoom : 0, ...(fade ? { WebkitMaskImage: "linear-gradient(to bottom, #000 82%, transparent)", maskImage: "linear-gradient(to bottom, #000 82%, transparent)" } : {}) }}>
        <div className="absolute left-0 top-0 origin-top-left transition-transform duration-700 ease-out" style={{ width, transform: `scale(${s}) translate(${-(focus?.x || 0)}px, ${-(focus?.y || 0)}px)` }}>
          {children}
        </div>
      </div>
    </div>
  );
};

// iPhone 15-style frame: 390x844 logical screen, dynamic island, 1px bezel highlight.
export const IPhone = ({ children, width = 280, label, dark = false }) => {
  const s = (width - 16) / 390;
  return (
    <div role="img" aria-label={label} className="relative shrink-0 rounded-[48px] bg-[rgb(17,17,18)] p-2 shadow-[inset_0_0_0_1px_rgba(255,255,255,0.14)]" style={{ width }} data-testid="iphone">
      <div aria-hidden className={`pointer-events-none relative select-none overflow-hidden rounded-[40px] ${dark ? "bg-[rgb(17,17,18)]" : "bg-[rgb(248,248,248)]"}`} style={{ height: 844 * s }}>
        <div className="absolute left-1/2 top-[11px] z-10 h-[30px] w-[100px] -translate-x-1/2 rounded-full bg-black" />
        <div className="absolute left-0 top-0 origin-top-left" style={{ width: 390, height: 844, transform: `scale(${s})` }}>
          <div className={`flex justify-between px-8 pt-4 text-[15px] font-semibold ${dark ? "text-white" : "text-ink"}`}><span>9:41</span><span>5G</span></div>
          {children}
        </div>
      </div>
    </div>
  );
};
