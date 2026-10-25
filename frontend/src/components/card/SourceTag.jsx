const shortUrl = (u) => {
  try {
    const p = new URL(u);
    return p.pathname === "/" ? p.hostname.replace(/^www\./, "") : p.pathname;
  } catch {
    return u;
  }
};

const TAG = "eyebrow inline-flex max-w-full items-center gap-1 text-[11px] text-quiet";

export const SourceTag = ({ fact, testId }) => {
  if (fact.source_type === "call")
    return (
      <span data-testid={testId} className={TAG}>
        {fact.call_no ? `Call ${fact.call_no}` : "Call"}
        {fact.updated_on_call && <span data-testid={`${testId}-updated`} title={fact.previous_value ? `Was: ${fact.previous_value}` : undefined}>· Updated on call {fact.updated_on_call}</span>}
      </span>
    );
  if (fact.source_type === "owner") return <span data-testid={testId} className={TAG}>You</span>;
  if (fact.source_type === "website")
    return <a data-testid={testId} href={fact.source_ref} target="_blank" rel="noreferrer" title={fact.source_ref} className={`${TAG} hover:text-ink`}>Website</a>;
  return <span data-testid={testId} title={fact.source_ref} className={TAG}>File</span>;
};

export const sourceDetail = (fact) => (fact.source_type === "website" ? shortUrl(fact.source_ref) : fact.source_type === "file" ? fact.source_ref : "");

export const sourceName = (o) => (o.source_type === "owner" ? "You" : o.source_type === "call" ? "Call" : o.source_type === "website" ? `Website (${shortUrl(o.source_ref)})` : o.source_ref);
