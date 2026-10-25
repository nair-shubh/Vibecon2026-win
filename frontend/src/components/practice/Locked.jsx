import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { UserRound } from "lucide-react";
import { api } from "../../lib/api";

export const useOpenCount = () => {
  const [n, setN] = useState(null);
  useEffect(() => {
    api.get("/card").then(({ data: { card: c } }) => setN(c.conflicts.length + (c.please_confirm || []).length + c.missing.length)).catch(() => {});
  }, []);
  return n;
};

export const LockedStart = ({ open }) => {
  const navigate = useNavigate();
  return (
    <div className="flex flex-col items-start gap-2 sm:items-end">
      <button type="button" onClick={() => navigate("/card#questions")} data-testid="start-round-button" className="btn btn-lg btn-primary">Start a practice round</button>
      {open !== null && <span className="text-sm text-body" data-testid="practice-locked-hint">{open ? `Answer ${open} question${open === 1 ? "" : "s"} first` : "Confirm your card first"}</span>}
    </div>
  );
};

export const PersonaPreview = ({ assistantName }) => {
  const [custs, setCusts] = useState(null);
  useEffect(() => { api.get("/practice/preview").then(({ data }) => setCusts(data.customers)).catch(() => setCusts([])); }, []);
  if (custs === null) return <p className="text-sm text-body" data-testid="persona-preview-loading">Building a few pretend customers from your card…</p>;
  if (!custs.length) return null;
  return (
    <section data-testid="persona-preview">
      <p className="eyebrow text-quiet">Preview: {assistantName} will practise with customers like these</p>
      <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {custs.map((c, i) => (
          <div key={i} className="rounded-panel border border-hairline bg-white p-5" data-testid={`persona-preview-${i}`}>
            <span className="grid h-10 w-10 place-items-center rounded-full bg-fill text-body"><UserRound className="h-5 w-5" /></span>
            <p className="mt-3 text-lg text-ink">{c.name}</p>
            <p className="eyebrow mt-1 text-quiet">{c.type_label}</p>
            <p className="mt-3 break-words text-[15px] text-body">{c.wants}</p>
          </div>
        ))}
      </div>
    </section>
  );
};
