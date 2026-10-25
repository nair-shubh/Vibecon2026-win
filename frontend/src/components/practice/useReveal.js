import { useEffect, useRef, useState } from "react";

// Reveals messages of a live run one per second per conversation; finished runs seen on load show at once.
export const useReveal = (runs, fastForward, ms = 1000) => {
  const [shown, setShown] = useState({});
  const seenLive = useRef(new Set());
  const loaded = useRef(false);

  useEffect(() => {
    if (!runs) return;
    setShown((prev) => {
      const next = { ...prev };
      runs.forEach((r) => {
        const live = r.status === "running" || seenLive.current.has(r.run_id);
        if (r.status === "running") seenLive.current.add(r.run_id);
        r.conversations.forEach((c) => {
          if (next[c.conv_id] === undefined) next[c.conv_id] = !loaded.current || !live ? c.messages.length : 0;
          if (fastForward[r.run_id] || (!live && loaded.current)) next[c.conv_id] = c.messages.length;
        });
      });
      loaded.current = true;
      return next;
    });
  }, [runs, fastForward]);

  useEffect(() => {
    const t = setInterval(() => {
      if (!runs) return;
      setShown((prev) => {
        let changed = false;
        const next = { ...prev };
        runs.forEach((r) => r.conversations.forEach((c) => {
          if ((next[c.conv_id] ?? 0) < c.messages.length) { next[c.conv_id] = (next[c.conv_id] ?? 0) + 1; changed = true; }
        }));
        return changed ? next : prev;
      });
    }, ms);
    return () => clearInterval(t);
  }, [runs, ms]);

  return shown;
};
