"use client";

import { BUYERS, CITIES, KINDS, MONTHS } from "@/lib/booking";

export interface RequestState { people: string; city: string; month: string; kind: string; buyer: string; budget: string; lead: string; origin: string }

const field = { display: "flex", flexDirection: "column", gap: 4 } as const;

/** The request for proposal, as a form. Everything is kept in the URL by the page. */
export default function RequestForm({ value, onChange }: { value: RequestState; onChange: (key: keyof RequestState, v: string) => void }) {
  const text = (key: keyof RequestState, label: string, type = "text") => (
    <label style={field}><span className="card-sub">{label}</span>
      <input className="search-input" style={{ paddingLeft: 10 }} type={type} value={value[key]} onChange={(e) => onChange(key, e.target.value)} />
    </label>
  );
  const choose = (key: keyof RequestState, label: string, options: string[], names?: string[]) => (
    <label style={field}><span className="card-sub">{label}</span>
      <select className="search-input" style={{ paddingLeft: 10 }} value={value[key]} onChange={(e) => onChange(key, e.target.value)}>
        {options.map((o, i) => <option key={o} value={o}>{names ? names[i] : o}</option>)}
      </select>
    </label>
  );
  return (
    <div className="card" style={{ display: "grid", gap: 10, alignContent: "start" }}>
      <div className="card-title">The request</div>
      {text("people", "People", "number")}
      {choose("city", "City", CITIES)}
      {choose("month", "Month", MONTHS.map((_, i) => String(i + 1)), MONTHS)}
      {choose("kind", "Kind of event", KINDS)}
      {choose("buyer", "Buyer", BUYERS)}
      {text("budget", "Budget per head (EUR)", "number")}
      {text("lead", "Days until the event", "number")}
      {choose("origin", "Guests come", ["domestic", "international"])}
    </div>
  );
}
