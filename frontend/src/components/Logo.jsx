export const Logo = ({ dark = false }) => (
  <a href="/" data-testid="brand-logo" className={`text-xl font-medium tracking-[-0.03em] ${dark ? "text-white" : "text-ink"}`}>
    Booked
  </a>
);
