"use client";

import { useState } from "react";

import type { Point } from "@/lib/kpi";

/** The last months of one KPI: a 2 px line, the latest month marked, and a hover readout of the month under the pointer. One series, so no
 *  legend; the card's title names it. `format` words a value as the card does. */
export default function Sparkline({ points, format, label }: { points: Point[]; format: (v: number) => string; label: string }) {
  const [hover, setHover] = useState<number | null>(null);
  const W = 200, H = 44, PAD = 5;
  if (points.length < 2) return <div className="card-sub">Too few months for a line.</div>;
  const values = points.map((p) => p.value);
  const lo = Math.min(...values), hi = Math.max(...values);
  const x = (i: number) => PAD + (i * (W - 2 * PAD)) / (points.length - 1);
  const y = (v: number) => (hi === lo ? H / 2 : H - PAD - ((v - lo) * (H - 2 * PAD)) / (hi - lo));
  const d = points.map((p, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(p.value).toFixed(1)}`).join(" ");
  const last = points.length - 1;
  const shown = hover ?? last;

  return (
    <div>
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" height={H} role="img" preserveAspectRatio="none"
           aria-label={`${label}, ${points[0].month} to ${points[last].month}`}
           onMouseLeave={() => setHover(null)}
           onMouseMove={(e) => {
             const box = e.currentTarget.getBoundingClientRect();
             const i = Math.round(((e.clientX - box.left) / box.width) * W / ((W - 2 * PAD) / last) - PAD / ((W - 2 * PAD) / last));
             setHover(Math.max(0, Math.min(last, i)));
           }}>
        <path d={d} fill="none" stroke="var(--green)" strokeWidth={2} strokeLinejoin="round" vectorEffect="non-scaling-stroke" />
        {hover !== null && <line x1={x(hover)} x2={x(hover)} y1={0} y2={H} stroke="var(--border)" strokeWidth={1} vectorEffect="non-scaling-stroke" />}
        <circle cx={x(shown)} cy={y(points[shown].value)} r={4} fill="var(--green)" stroke="var(--white)" strokeWidth={2} />
      </svg>
      <div className="card-sub" style={{ marginTop: 2, minHeight: 16 }} aria-live="polite">
        {hover !== null ? `${points[hover].month}: ${format(points[hover].value)}` : `${points[0].month} to ${points[last].month}`}
      </div>
    </div>
  );
}
