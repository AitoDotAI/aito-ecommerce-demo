"use client";

import Sparkline from "@/components/kpi/Sparkline";
import KindBadge from "@/components/kpi/KindBadge";
import { cardFacts, changeText, formatKpi, KPI_LABEL, monthLabel, type Kpi, type Series } from "@/lib/kpi";

/** One KPI: its latest month, the change from the month before and from a year earlier (only when the data holds those months), and the
 *  last 12 months. The whole card is the button that opens the KPI's Aito panel. */
export default function KpiCard({ kpi, series, selected, onSelect }: {
  kpi: Kpi; series: Series | undefined; selected: boolean; onSelect: () => void;
}) {
  const facts = series ? cardFacts(series.points) : null;
  const fmt = (v: number) => formatKpi(kpi, v);
  return (
    <button type="button" className="card" onClick={onSelect} aria-pressed={selected} data-kpi={kpi}
            style={{ textAlign: "left", cursor: "pointer", font: "inherit", width: "100%",
                     outline: selected ? "2px solid var(--green)" : undefined, outlineOffset: -1 }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
        <div className="card-title" style={{ margin: 0 }}>{KPI_LABEL[kpi]}</div>
        {series && <KindBadge kind={series.kind} />}
      </div>
      {!facts && <div style={{ height: 96, background: "var(--border-light)", borderRadius: 6, marginTop: 8 }} />}
      {facts && !facts.latest && <div className="card-sub" style={{ marginTop: 8 }}>No months with data in this selection.</div>}
      {facts?.latest && (
        <>
          <div style={{ fontSize: 24, fontWeight: 800, marginTop: 6 }}>{fmt(facts.latest.value)}</div>
          <div className="card-sub">
            {monthLabel(facts.latest.month)}
            {kpi === "churn" && facts.latest.n !== undefined && ` · of ${facts.latest.n.toLocaleString("en-GB")} buyers`}
          </div>
          <div style={{ fontSize: 13, marginTop: 6 }}>
            {facts.previous ? <>{changeText(kpi, facts.latest.value, facts.previous.value)} from the month before</> : "No month before it in the data"}
          </div>
          <div className="card-sub">
            {facts.yearAgo ? <>{changeText(kpi, facts.latest.value, facts.yearAgo.value)} from a year earlier</> : "No same month a year earlier"}
          </div>
          <div style={{ marginTop: 8 }}><Sparkline points={facts.last12} format={fmt} label={KPI_LABEL[kpi]} /></div>
        </>
      )}
    </button>
  );
}
