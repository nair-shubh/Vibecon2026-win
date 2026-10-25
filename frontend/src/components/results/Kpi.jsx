export const Kpi = ({ label, value, sub, testId }) => (
  <div className="bg-white p-4 sm:p-5">
    <p className="text-sm text-body">{label}</p>
    <p className="mt-1 text-[28px] font-normal leading-tight tracking-[-0.03em] text-ink sm:text-[32px]" data-testid={testId}>{value}</p>
    {sub && <p className="text-xs text-body">{sub}</p>}
  </div>
);
