import { useEffect, useState } from "react";
import axios from "axios";
import { RateChart } from "../results/RateChart";

const usd = (n) => `$${Number(n || 0).toLocaleString(undefined, { maximumFractionDigits: 2 })}`;

const Tile = ({ label, value, testId, i, note }) => (
  <div className={`border-hairline p-4 sm:p-5 ${i % 2 === 0 ? "border-r" : ""} ${i < 2 ? "border-b sm:border-b-0" : ""} ${i === 1 ? "sm:border-r" : ""}`}>
    <p className="text-sm text-body">{label}</p>
    <p className="mt-1 text-2xl font-medium tracking-[-0.02em] text-ink sm:text-3xl" data-testid={testId}>{value}</p>
    {note && <p className="eyebrow mt-1 text-[10px] text-quiet">From practice</p>}
  </div>
);

const Frame = ({ children, title }) => (
  <div data-testid="product-preview" className="overflow-hidden rounded-panel border border-hairline bg-white">
    <div className="flex items-center justify-between border-b border-hairline px-4 py-3 sm:px-6">
      <div className="flex items-center gap-2">
        {[0, 1, 2].map((i) => <span key={i} className="h-2.5 w-2.5 rounded-full bg-hairline" />)}
      </div>
      <p className="eyebrow truncate pl-4 text-quiet">{title}</p>
    </div>
    {children}
  </div>
);

export const ProductPreview = () => {
  const [d, setD] = useState(undefined);
  useEffect(() => {
    axios.get(`${process.env.REACT_APP_BACKEND_URL}/api/public/demo-preview`).then(({ data }) => setD(data)).catch(() => setD({ available: false }));
  }, []);
  if (d === undefined) return <div className="h-[420px] animate-pulse rounded-panel border border-hairline bg-soft" data-testid="preview-loading" />;
  if (!d.available)
    return (
      <Frame title="Results">
        <p className="px-6 py-20 text-center text-body" data-testid="preview-empty">The live demo is still being set up. Check back in a few minutes.</p>
      </Frame>
    );
  const s = d.stats;
  const p = d.mode === "practice" ? d.practice : null;
  return (
    <Frame title={`Results · ${d.business_name} (sample business)`}>
      <div className="grid grid-cols-2 border-b border-hairline sm:grid-cols-4" data-testid={`preview-mode-${d.mode}`}>
        {p ? (
          <>
            <Tile i={0} label="Driving test" note value={p.test ? `${p.test.booked}/${p.test.total}` : "–"} testId="preview-test" />
            <Tile i={1} label="Booking rate" note value={p.booking_rate === null ? "–" : `${p.booking_rate}%`} testId="preview-practice-rate" />
            <Tile i={2} label="Mistakes caught" note value={p.mistakes} testId="preview-mistakes" />
            <Tile i={3} label="Lessons kept" note value={p.lessons_kept} testId="preview-lessons" />
          </>
        ) : (
          <>
            <Tile i={0} label="Calls made" value={s.calls} testId="preview-calls" />
            <Tile i={1} label="Booked" value={s.booked} testId="preview-booked" />
            <Tile i={2} label="Booking rate" value={s.booking_rate === null ? "–" : `${s.booking_rate}%`} testId="preview-rate" />
            <Tile i={3} label="Money collected" value={usd(s.money.total)} testId="preview-money" />
          </>
        )}
      </div>
      <div className="px-4 pb-5 pt-5 sm:px-6">
        <p className="text-base font-medium text-ink">Booking rate over time</p>
        <p className="text-sm text-body">{d.assistant_name}'s practice rounds and driving test, then real calls.</p>
        <RateChart chart={d.chart} />
      </div>
    </Frame>
  );
};
