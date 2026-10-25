export const Mark = ({ className = "h-6 w-6" }) => (
  <svg viewBox="0 0 64 64" fill="none" stroke="currentColor" strokeLinecap="round" strokeLinejoin="round" className={className} aria-hidden data-testid="brand-mark">
    <line x1="16" y1="8" x2="16" y2="52" strokeWidth="9" />
    <circle cx="36" cy="38" r="16" strokeWidth="9" />
    <path d="M30 38.5 L34.5 43 L42.5 34" strokeWidth="4.6" />
  </svg>
);

export const Logo = ({ dark = false, href = "/" }) => (
  <a href={href} data-testid="brand-logo" className={`inline-flex items-center gap-2 text-xl font-medium tracking-[-0.03em] ${dark ? "text-white" : "text-ink"}`}>
    <Mark className="h-6 w-6" />
    Booked
  </a>
);
