import { Globe, FileText, UserRound, PhoneCall } from "lucide-react";

const shortUrl = (u) => {
  try {
    const p = new URL(u);
    return p.pathname === "/" ? p.hostname.replace(/^www\./, "") : p.pathname;
  } catch {
    return u;
  }
};

export const SourceTag = ({ fact, testId }) => {
  if (fact.source_type === "call")
    return (
      <span data-testid={testId} className="inline-flex items-center gap-1 rounded-full border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-[11px] font-semibold text-emerald-700">
        <PhoneCall className="h-3 w-3" /> {fact.call_no ? `Call ${fact.call_no}` : "Call"}
        {fact.updated_on_call && <span data-testid={`${testId}-updated`} className="font-normal" title={fact.previous_value ? `Was: ${fact.previous_value}` : undefined}>· Updated on call {fact.updated_on_call}</span>}
      </span>
    );
  if (fact.source_type === "owner")
    return (
      <span data-testid={testId} className="inline-flex items-center gap-1 rounded-full border border-violet-200 bg-violet-50 px-2 py-0.5 text-[11px] font-semibold text-violet-700">
        <UserRound className="h-3 w-3" /> You
      </span>
    );
  if (fact.source_type === "website")
    return (
      <a data-testid={testId} href={fact.source_ref} target="_blank" rel="noreferrer" title={fact.source_ref}
        className="inline-flex max-w-full items-center gap-1 rounded-full border border-sky-200 bg-sky-50 px-2 py-0.5 text-[11px] font-semibold text-sky-800 hover:border-sky-400">
        <Globe className="h-3 w-3 shrink-0" /> Website <span className="truncate font-normal">· {shortUrl(fact.source_ref)}</span>
      </a>
    );
  return (
    <span data-testid={testId} title={fact.source_ref} className="inline-flex max-w-full items-center gap-1 rounded-full border border-amber-200 bg-amber-50 px-2 py-0.5 text-[11px] font-semibold text-amber-800">
      <FileText className="h-3 w-3 shrink-0" /> File <span className="truncate font-normal">· {fact.source_ref}</span>
    </span>
  );
};

export const sourceName = (o) => (o.source_type === "owner" ? "You" : o.source_type === "call" ? "Call" : o.source_type === "website" ? `Website (${shortUrl(o.source_ref)})` : o.source_ref);
