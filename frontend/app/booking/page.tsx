"use client";

import { Suspense, useEffect, useState } from "react";

import { apiFetch } from "@/lib/api";
import { bookingPanel } from "@/lib/booking-panel";
import type { BookingExtras, BookingVenues } from "@/lib/booking";
import { usePagePanel } from "@/components/shell/ShellState";
import ErrorState from "@/components/shell/ErrorState";
import ExtraList from "@/components/booking/ExtraList";
import RequestForm, { type RequestState } from "@/components/booking/RequestForm";
import VenueList from "@/components/booking/VenueList";
import { useUrlState } from "@/lib/use-url-state";

const DEFAULTS: RequestState = { people: "100", city: "Bangalore", month: "10", kind: "conference", buyer: "corporate", budget: "120", lead: "90", origin: "domestic" };

/** Booking (ADR 0066): a request for proposal comes in; which venues to propose and what to add. Generated data, fictional venues. */
function Booking() {
  usePagePanel(bookingPanel(), { title: "Booking", description: "Which venues to propose to a meeting request, and which extras to add.", breadcrumb: "Demos › Booking" });
  const [people, setPeople] = useUrlState("people", DEFAULTS.people);
  const [city, setCity] = useUrlState("city", DEFAULTS.city);
  const [month, setMonth] = useUrlState("month", DEFAULTS.month);
  const [kind, setKind] = useUrlState("kind", DEFAULTS.kind);
  const [buyer, setBuyer] = useUrlState("buyer", DEFAULTS.buyer);
  const [budget, setBudget] = useUrlState("budget", DEFAULTS.budget);
  const [lead, setLead] = useUrlState("lead", DEFAULTS.lead);
  const [origin, setOrigin] = useUrlState("origin", DEFAULTS.origin);
  const [venue, setVenue] = useUrlState("venue", "");
  const request: RequestState = { people, city, month, kind, buyer, budget, lead, origin };
  const setters = { people: setPeople, city: setCity, month: setMonth, kind: setKind, buyer: setBuyer, budget: setBudget, lead: setLead, origin: setOrigin };
  const query = new URLSearchParams(request as unknown as Record<string, string>).toString();

  const [venues, setVenues] = useState<BookingVenues | null>(null);
  const [extras, setExtras] = useState<BookingExtras | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setVenues(null);
    apiFetch<BookingVenues>(`/api/booking/venues?${query}`).then((v) => { setVenues(v); setError(null); }).catch((e) => setError(String(e)));
  }, [query]);
  useEffect(() => {
    setExtras(null);
    if (venue) apiFetch<BookingExtras>(`/api/booking/extras?venue=${venue}&${query}`).then(setExtras).catch((e) => setError(String(e)));
  }, [venue, query]);

  if (error) return <ErrorState title="Couldn't load the booking answers" message={error} command="AITO_API_URL=http://127.0.0.1:9031 uv run python -m booking_demo.load" />;
  const chosen = venues?.ranked.find((v) => v.venue_id === venue);
  return (
    <div className="fade-in">
      <div className="page-header">
        <div className="page-title">Booking</div>
        <div className="page-desc">
          A request for proposal comes in. Aito reads past proposals and says which venues are likely to be accepted, with the evidence,
          and which extras to add. Generated data, fictional venues.
          {(venues?.recorded || extras?.recorded) && <strong> Recorded run: the engine was not reachable, so this is an earlier answer.</strong>}
        </div>
      </div>
      <div style={{ display: "grid", gridTemplateColumns: "minmax(200px,260px) minmax(280px,1fr) minmax(240px,340px)", gap: 12, alignItems: "start" }}>
        <RequestForm value={request} onChange={(k, v) => setters[k](v)} />
        {venues ? <VenueList data={venues} chosen={venue} onChoose={setVenue} /> : <div className="card" style={{ height: 160, background: "var(--border-light)" }} />}
        <ExtraList data={extras} venueName={chosen?.name ?? ""} />
      </div>
    </div>
  );
}

export default function Page() { return <Suspense fallback={null}><Booking /></Suspense>; }
