"use client";

import { extraName, percent, type BookingExtras } from "@/lib/booking";

/** Extras to add to the proposal of the chosen venue, strongest first; the ones the data does not support are named apart. */
export default function ExtraList({ data, venueName }: { data: BookingExtras | null; venueName: string }) {
  return (
    <div className="card" style={{ display: "grid", gap: 8, alignContent: "start" }}>
      <div className="card-title">Extras to add{venueName ? `: ${venueName}` : ""}</div>
      {!data && <div className="card-sub">Choose a venue to see which extras the buyer is likely to add.</div>}
      {data?.extras.map((e) => (
        <div key={e.extra} className="card">
          <div style={{ display: "flex", justifyContent: "space-between" }}><strong>{extraName(e.extra)}</strong><strong>{percent(e.p)}</strong></div>
          <div className="card-sub">{e.support} similar proposals</div>
          {e.reasons.map((r) => <div key={r.text} className="card-sub">× {r.lift.toFixed(2)} {r.text}</div>)}
        </div>
      ))}
      {data && data.not_enough_history.length > 0 && (
        <div className="card-sub">Not enough history to say: {data.not_enough_history.map(extraName).join(", ")}</div>
      )}
    </div>
  );
}
