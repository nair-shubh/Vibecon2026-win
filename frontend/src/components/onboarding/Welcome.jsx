import { useEffect, useState } from "react";
import { X } from "lucide-react";
import { api } from "../../lib/api";

const KEY = "demo_welcome_dismissed";
const LINKS = [["/card", "Card"], ["/practice", "Practice"], ["/golive", "Go Live"], ["/results", "Results"]];

export const useWelcome = () => {
  const [open, setOpen] = useState(() => localStorage.getItem(KEY) !== "1");
  const close = () => { localStorage.setItem(KEY, "1"); setOpen(false); };
  return { open, close, reopen: () => setOpen(true) };
};

export const WelcomeCard = ({ onClose }) => {
  const [b, setB] = useState(null);
  useEffect(() => { api.get("/onboarding").then(({ data }) => setB(data.business || data)).catch(() => {}); }, []);
  const ava = b?.assistant_name || "the assistant";
  const name = b?.business_name || "this business";
  return (
    <div className="mx-auto max-w-container px-4 pt-6 sm:px-6 lg:px-8">
      <section data-testid="welcome-card" className="relative rounded-panel border border-hairline bg-soft p-5 sm:p-6">
        <button type="button" onClick={onClose} aria-label="Dismiss welcome" data-testid="welcome-dismiss" className="absolute right-4 top-4 rounded-full p-1 text-body hover:bg-white">
          <X className="h-4 w-4" />
        </button>
        <h2 className="font-display text-xl font-medium text-ink">Welcome to the demo</h2>
        <p className="mt-1 text-sm text-body" data-testid="welcome-what">{ava} is an AI phone assistant that learns {name}'s facts, practices, then calls customers who agreed and books them in.</p>
        <ol className="mt-3 space-y-1 text-sm text-body">
          <li><strong>Teach:</strong> {ava} studied the website and built the business card.</li>
          <li><strong>Practice:</strong> {ava} practiced with pretend customers and passed a driving test.</li>
          <li><strong>Go Live:</strong> {ava} calls people who agreed to be contacted and books open times.</li>
        </ol>
        <p className="mt-3 text-sm font-semibold text-ink" data-testid="welcome-try">Try it: Go Live → add your own name and number, tick the consent box, press Start, and your phone rings.</p>
        <div className="mt-3 flex flex-wrap gap-2">
          {LINKS.map(([to, label]) => (
            <a key={to} href={to} data-testid={`welcome-link-${label.toLowerCase().replace(" ", "-")}`} className="rounded-full bg-white px-3 py-1 text-sm font-semibold text-ink hover:bg-fill">{label}</a>
          ))}
        </div>
      </section>
    </div>
  );
};
