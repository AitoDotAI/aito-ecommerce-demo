"use client";

import { FORM_WORDS, percent, type BookingVenues } from "@/lib/booking";

/** The ranked venues. A probability is the chance that this proposal is accepted, not a share of a choice. */
export default function VenueList({ data, chosen, onChoose }: { data: BookingVenues; chosen: string; onChoose: (id: string) => void }) {
  return (
    <div className="card" style={{ display: "grid", gap: 8, alignContent: "start" }}>
      <div className="card-title">Venues to propose</div>
      <div className="card-sub">
        Chance that this proposal is accepted. {data.fit} of {data.in_city} venues in the city hold the group. Several venues side by
        side are not alternatives that add up to a choice: a buyer accepts one proposal of several.
      </div>
      {data.ranked.length === 0 && <div className="card-sub">No venue has enough similar proposals to say.</div>}
      {data.ranked.map((v) => (
        <button key={v.venue_id} onClick={() => onChoose(v.venue_id)} className="card"
                style={{ textAlign: "left", cursor: "pointer", borderColor: v.venue_id === chosen ? "var(--aito-teal)" : undefined }}>
          <div style={{ display: "flex", justifyContent: "space-between", gap: 8 }}>
            <strong>{v.name}</strong><strong>{percent(v.p)}</strong>
          </div>
          <div className="card-sub">{v.support} similar proposals, {FORM_WORDS[v.form]}</div>
          {v.reasons.map((r) => <div key={r.text} className="card-sub">× {r.lift.toFixed(2)} {r.text}</div>)}
        </button>
      ))}
      {data.not_enough_history.length > 0 && (
        <div className="card-sub" style={{ color: "var(--text-muted)" }}>
          Not enough history to say: {data.not_enough_history.map((v) => `${v.name} (${v.support})`).join(", ")}
        </div>
      )}
    </div>
  );
}
