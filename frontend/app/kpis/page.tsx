"use client";

import { Suspense, useEffect, useState } from "react";

import { apiFetch } from "@/lib/api";
import { kpiPanel } from "@/lib/panel-content";
import { useUrlState } from "@/lib/use-url-state";
import { usePagePanel } from "@/components/shell/ShellState";
import ErrorState from "@/components/shell/ErrorState";
import KpiCard from "@/components/kpi/KpiCard";
import KpiPanel, { type PanelAnswers } from "@/components/kpi/KpiPanel";
import { cardFacts, KPI_LABEL, parseSegment, segmentParam, type Choices, type Kpi, type Series } from "@/lib/kpi";

const API = "/api/kpi/v1";
const SEGMENT_LABEL: Record<string, string> = { channel: "Channel", pets: "Pet household" };

function query(params: Record<string, string>): string {
  const q = new URLSearchParams(Object.entries(params).filter(([, v]) => v !== ""));
  return q.toString() ? `?${q}` : "";
}

/**
 * The KPI dashboard (ADR 0065): five KPIs by month and segment, and beside the chosen one what Aito adds: why it moved, its drivers, next
 * month and the actions. Every block says what kind of answer it is, and a block the API cannot answer shows the API's reason.
 */
function KpiDashboard() {
  usePagePanel(kpiPanel(), {
    title: "KPIs",
    description: "Five numbers by month, and beside each what Aito adds.",
    breadcrumb: "Run the shop › KPIs",
  });
  const [segmentRaw, setSegmentRaw] = useUrlState("segment", "");
  const [kpiRaw, setKpi] = useUrlState("kpi", "revenue");
  const segment = parseSegment(segmentRaw);
  const [choices, setChoices] = useState<Choices | null>(null);
  const [series, setSeries] = useState<Partial<Record<Kpi, Series>>>({});
  const [error, setError] = useState<string | null>(null);
  const [panel, setPanelAnswers] = useState<PanelAnswers>({ errors: {} });

  const kpis = choices?.kpis ?? (["revenue", "margin", "orders", "aov", "churn"] as Kpi[]);
  const kpi = (kpis as string[]).includes(kpiRaw) ? (kpiRaw as Kpi) : "revenue";

  useEffect(() => {
    apiFetch<Choices>(`${API}/choices`).then(setChoices).catch((e) => setError(`${API}/choices: ${e}`));
  }, []);

  useEffect(() => {
    setSeries({});
    setError(null);
    for (const k of kpis) {
      apiFetch<Series>(`${API}/series${query({ kpi: k, segment: segmentRaw })}`)
        .then((s) => setSeries((prev) => ({ ...prev, [k]: s })))
        .catch((e) => setError(`${API}/series (${k}): ${e}`));
    }
  }, [segmentRaw, choices]); // eslint-disable-line react-hooks/exhaustive-deps

  const latest = series[kpi] ? cardFacts(series[kpi]!.points).latest?.month : undefined;

  useEffect(() => {
    setPanelAnswers({ errors: {} });
    const seg = segmentRaw;
    const load = <K extends keyof Omit<PanelAnswers, "errors">>(key: K, path: string) =>
      apiFetch<NonNullable<PanelAnswers[K]>>(path)
        .then((a) => setPanelAnswers((p) => ({ ...p, [key]: a })))
        .catch((e) => setPanelAnswers((p) => ({ ...p, errors: { ...p.errors, [key]: `${path.split("?")[0]}: ${e}` } })));
    load("drivers", `${API}/drivers${query({ kpi, segment: seg })}`);
    load("forecast", `${API}/forecast${query({ kpi, segment: seg })}`);
    load("actions", `${API}/actions${query({ kpi, segment: seg })}`);
    if (latest) load("whyMoved", `${API}/why-moved${query({ kpi, month: latest, segment: seg })}`);
  }, [kpi, segmentRaw, latest]);

  return (
    <div className="fade-in">
      <div className="page-header">
        <div className="page-title">KPIs</div>
        <div className="page-desc">
          Revenue, margin, orders, average order and churn by month. Choose one to see why it moved, what drives it, where it is heading and
          what to do, each labelled counted, arithmetic or Aito.
        </div>
      </div>

      <div className="card" style={{ display: "flex", gap: 12, alignItems: "center", flexWrap: "wrap", marginBottom: 16 }}>
        <label htmlFor="kpi-segment" style={{ fontSize: 13, fontWeight: 700 }}>Segment</label>
        <select id="kpi-segment" value={segmentRaw} onChange={(e) => setSegmentRaw(e.target.value)} style={{ font: "inherit", padding: "4px 8px" }}>
          <option value="">The whole shop</option>
          {choices && Object.entries(choices.segments).map(([field, values]) => (
            <optgroup key={field} label={SEGMENT_LABEL[field] ?? field}>
              {values.map((v) => <option key={v} value={segmentParam({ field, value: v })}>{v}</option>)}
            </optgroup>
          ))}
        </select>
        {segment && <span className="card-sub">Showing {SEGMENT_LABEL[segment.field] ?? segment.field.toLowerCase()}: {segment.value}</span>}
      </div>

      {error && <ErrorState title="Couldn't load the KPIs" message={error} command="./do dev" />}

      <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(190px, 1fr))", gap: 12 }}>
        {kpis.map((k) => <KpiCard key={k} kpi={k} series={series[k]} selected={k === kpi} onSelect={() => setKpi(k)} />)}
      </div>

      <h2 style={{ fontSize: 16, margin: "20px 0 10px" }}>{KPI_LABEL[kpi]}: what Aito adds</h2>
      <KpiPanel kpi={kpi} answers={panel} />
    </div>
  );
}

export default function KpisPage() {
  return <Suspense fallback={null}><KpiDashboard /></Suspense>;
}
