import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { api } from "../../lib/api";
import { useAuth } from "../../context/AuthContext";

const Ctx = createContext(null);

export const computeNextStep = ({ cardConfirmed, roundsDone, passed, calling }) => {
  if (!cardConfirmed) return { key: "card", label: "Finish your card", to: "/card" };
  if (!passed) return roundsDone ? { key: "test", label: "Take driving test", to: "/practice" } : { key: "practice", label: "Run practice", to: "/practice" };
  if (!calling) return { key: "start", label: "Start calling", to: "/golive" };
  return { key: "results", label: "View results", to: "/results" };
};

export const stepsFor = (s) => {
  const teach = s.cardConfirmed, practice = teach && s.passed;
  return [["Teach", teach ? "done" : "current"], ["Practice", practice ? "done" : teach ? "current" : "locked"], ["Go Live", practice ? (s.calling ? "done" : "current") : "locked"]];
};

export const isCalling = (g) => !!g && !g.locked && (g.running || (g.people || []).some((p) => p.status !== "waiting"));

export const NextStepProvider = ({ children }) => {
  const { user } = useAuth();
  const [base, setBase] = useState(null);
  const [over, setOver] = useState({});
  const load = useCallback(() => Promise.all([
    api.get("/card").catch(() => null), api.get("/practice").catch(() => null), api.get("/golive").catch(() => null),
  ]).then(([c, p, g]) => setBase({
    business: c?.data?.business?.business_name || "",
    assistant: c?.data?.business?.assistant_name || "",
    cardConfirmed: !!c?.data?.card?.confirmed_at,
    roundsDone: !!p && (p.data.next_round > 3 || p.data.can_test),
    passed: !!g && !g.data.locked,
    calling: isCalling(g?.data),
  })), []);
  useEffect(() => { if (user) load(); else { setBase(null); setOver({}); } }, [user?.user_id, load]); // eslint-disable-line react-hooks/exhaustive-deps
  const state = base ? { ...base, ...over } : null;
  return <Ctx.Provider value={{ state, setOver, refresh: load }}>{children}</Ctx.Provider>;
};

// Pages pass the fresher state they already hold; everything else comes from the provider.
export const useNextStep = (overrides) => {
  const ctx = useContext(Ctx);
  const key = JSON.stringify(overrides || {});
  useEffect(() => { if (ctx && overrides) ctx.setOver(overrides); }, [key]); // eslint-disable-line react-hooks/exhaustive-deps
  const state = ctx?.state;
  return { state, step: state ? computeNextStep(state) : null, refresh: ctx?.refresh };
};

export const NextButton = ({ step, testId = "next-step-button", large = true }) => {
  const navigate = useNavigate();
  const { pathname } = useLocation();
  if (!step || (large && !pathname.startsWith(step.to))) return null;
  return <button type="button" onClick={() => navigate(step.to)} data-testid={testId} className={`btn btn-primary ${large ? "btn-lg" : ""}`}>{step.label}</button>;
};
