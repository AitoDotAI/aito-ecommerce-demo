"use client";

import type { ReactNode } from "react";

import KindBadge from "@/components/kpi/KindBadge";
import {
  changeText, formatKpi, KPI_LABEL, monthLabel, probabilityText,
  type Actions, type Answer, type ChurnForecast, type Drivers, type Kind, type Kpi, type SeasonalForecast, type WhyMoved,
} from "@/lib/kpi";

export interface PanelAnswers {
  whyMoved?: Answer<WhyMoved>; drivers?: Answer<Drivers>; forecast?: Answer<SeasonalForecast | ChurnForecast>; actions?: Answer<Actions>;
  errors: Partial<Record<"whyMoved" | "drivers" | "forecast" | "actions", string>>;
}

const FIELD_LABEL: Record<string, string> = { channel: "By channel", pets: "By pet household" };
const eur = (v: number) => `${v < 0 ? "−" : ""}€${Math.abs(v).toLocaleString("en-GB", { maximumFractionDigits: 2, minimumFractionDigits: 2 })}`;

/** One block: its number in the order, its title, its kind badge, and either its answer, the API's reason it has none, or the error. */
function Block({ n, title, kind, answer, error, children }: {
  n: number; title: string; kind?: Kind; answer: { available: boolean; reason?: unknown } | undefined; error?: string; children: () => ReactNode;
}) {
  return (
    <section className="card" data-block={title} style={{ marginBottom: 12 }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8, marginBottom: 6 }}>
        <div className="card-title" style={{ margin: 0 }}>{n}. {title}</div>
        {kind && <KindBadge kind={kind} />}
      </div>
      {error && <div role="alert" style={{ color: "var(--red)", fontSize: 13 }}>Couldn&apos;t load: {error}</div>}
      {!error && !answer && <div style={{ height: 48, background: "var(--border-light)", borderRadius: 6 }} />}
      {!error && answer && !answer.available && <div className="card-sub" data-unavailable="block">Not available: {String(answer.reason)}</div>}
      {!error && answer?.available && children()}
    </section>
  );
}

export default function KpiPanel({ kpi, answers }: { kpi: Kpi; answers: PanelAnswers }) {
  const { whyMoved, drivers, forecast, actions, errors } = answers;
  return (
    <aside aria-label={`${KPI_LABEL[kpi]}: what Aito adds`}>
      <Block n={1} title="Why it moved" kind={whyMoved?.kind} answer={whyMoved} error={errors.whyMoved}>
        {() => {
          const w = whyMoved as WhyMoved;
          return (
            <>
              <div style={{ fontSize: 13, marginBottom: 8 }}>
                {monthLabel(w.month)}: {changeText(kpi, w.this_month, w.previous)} from {monthLabel(w.previous_month)}. The parts below add up
                to the change, to the cent.
              </div>
              {Object.entries(w.by).map(([field, parts]) => (
                <div key={field} style={{ marginBottom: 8 }}>
                  <div style={{ fontSize: 12, fontWeight: 700 }}>{FIELD_LABEL[field] ?? field} · largest {parts.length} of {w.values[field]}</div>
                  <table style={{ width: "100%", fontSize: 13 }}>
                    <tbody>
                      {parts.map((p) => (
                        <tr key={p.value}>
                          <td>{p.value}</td>
                          <td style={{ textAlign: "right", fontVariantNumeric: "tabular-nums" }}>{changeText(kpi, p.this_month, p.previous_month)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ))}
              {!w.unusual.available && <div className="card-sub" data-unavailable="unusual">What is unusual this month (Aito): not available: {"reason" in w.unusual ? w.unusual.reason : ""}</div>}
            </>
          );
        }}
      </Block>

      <Block n={2} title="Top drivers" kind={drivers?.kind} answer={drivers} error={errors.drivers}>
        {() => {
          const d = drivers as Drivers;
          return (
            <>
              <table style={{ width: "100%", fontSize: 13 }}>
                <tbody>
                  {d.drivers.map((r) => (
                    <tr key={`${r.field}:${r.value}`}>
                      <td>{r.field}: {r.value}</td>
                      <td style={{ textAlign: "right" }}>churn {(r.churn_rate * 100).toFixed(0)} % against {(r.churn_rate_overall * 100).toFixed(0)} %</td>
                      <td style={{ textAlign: "right" }} className="card-sub">{r.enough ? `n ${r.n}` : `n ${r.n}, too few to rely on`}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <div className="card-sub" style={{ marginTop: 6 }}>{d.evidence}.</div>
            </>
          );
        }}
      </Block>

      <Block n={3} title="Next month" kind={forecast?.kind as Kind | undefined} answer={forecast} error={errors.forecast}>
        {() => {
          if ((forecast as ChurnForecast).expected_to_leave !== undefined) {
            const f = forecast as ChurnForecast;
            return (
              <>
                <div style={{ fontSize: 13 }}>
                  About <strong>{Math.round(f.expected_to_leave).toLocaleString("en-GB")}</strong> of {f.active_customers.toLocaleString("en-GB")} active
                  customers are expected to stop ordering in {f.horizon} ({Math.round(f.interval[0])}–{Math.round(f.interval[1])}, {f.interval_note});{" "}
                  {f.likely_to_leave} are more likely to leave than not.
                </div>
                <div className="card-sub" style={{ marginTop: 6 }}>{f.evidence}.</div>
              </>
            );
          }
          const f = forecast as SeasonalForecast;
          const next = f.months[0];
          const p = probabilityText(f.p_next_above_this_month, f.p_basis);
          return (
            <>
              <div style={{ fontSize: 13 }}>
                {monthLabel(next.month)}: about <strong>{formatKpi(kpi, next.point)}</strong>, range {formatKpi(kpi, next.low)} to {formatKpi(kpi, next.high)}.
              </div>
              {p && <div style={{ fontSize: 13, marginTop: 4 }}>{p}.</div>}
              <div className="card-sub" style={{ marginTop: 6 }}>
                {f.method_note} The same month a year earlier, scaled by the recent trend; the range is from the method&apos;s own errors over{" "}
                {f.errors_replayed} replayed months{f.enough ? "" : " (too few to rely on)"}.
              </div>
            </>
          );
        }}
      </Block>

      <Block n={4} title="Top actions" kind={actions?.kind} answer={actions} error={errors.actions}>
        {() => {
          const a = actions as Actions;
          if (a.actions.length === 0) return <div className="card-sub">No customer in this selection is more likely to leave than not.</div>;
          return (
            <>
              <table style={{ width: "100%", fontSize: 13 }}>
                <tbody>
                  {a.actions.map((r) => (
                    <tr key={r.label}>
                      <td>{r.label}</td>
                      <td style={{ textAlign: "right" }}>best for {r.best_for} of {a.customers_ranked}</td>
                      <td style={{ textAlign: "right" }}>{eur(r.net_vs_none_eur)} over no action</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <div className="card-sub" style={{ marginTop: 6 }}>{a.evidence}.</div>
            </>
          );
        }}
      </Block>
    </aside>
  );
}
