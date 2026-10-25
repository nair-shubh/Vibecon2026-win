import { Bar, BarChart, ResponsiveContainer, XAxis, YAxis, LabelList } from "recharts";

export const BookingChart = ({ chart }) => {
  if (!chart.length) return null;
  const data = chart.map((c) => ({ name: `Round ${c.round}`, rate: c.rate, label: `${c.booked}/${c.completed} · ${c.rate}%` }));
  return (
    <section data-testid="booking-chart" className="rounded-panel border border-hairline bg-white p-5 sm:p-6">
      <h3 className="font-display text-lg font-medium text-ink">Booking rate per round</h3>
      <div className="mt-4 h-52 w-full">
        <ResponsiveContainer>
          <BarChart data={data} margin={{ top: 24, right: 8, left: -16, bottom: 0 }}>
            <XAxis dataKey="name" tickLine={false} axisLine={false} fontSize={12} />
            <YAxis domain={[0, 100]} tickFormatter={(v) => `${v}%`} fontSize={12} tickLine={false} axisLine={false} />
            <Bar dataKey="rate" fill="#111112" radius={[8, 8, 0, 0]} maxBarSize={64} animationDuration={500}>
              <LabelList dataKey="label" position="top" fontSize={12} fill="#505761" />
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
      <ul className="sr-only">{chart.map((c) => <li key={c.round} data-testid={`chart-round-${c.round}`}>Round {c.round}: {c.booked} of {c.completed} booked ({c.rate}%)</li>)}</ul>
    </section>
  );
};
