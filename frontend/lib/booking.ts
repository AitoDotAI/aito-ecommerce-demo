/** The booking demo's API shapes and wording (ADR 0066). A probability here is the chance that THIS proposal is accepted:
 *  a buyer accepts one proposal of several, so the numbers of several venues are not alternatives that add up to one. */

export interface BookingReason { text: string; lift: number }
export interface BookingVenue { venue_id: string; name: string; p: number; support: number; form: "id" | "properties"; reasons: BookingReason[] }
export interface BookingVenues {
  ranked: BookingVenue[];
  not_enough_history: Array<{ venue_id: string; name: string; support: number }>;
  in_city: number;
  fit: number;
  recorded: boolean;
}
export interface BookingExtra { extra: string; p: number; support: number; reasons: BookingReason[] }
export interface BookingExtras { extras: BookingExtra[]; not_enough_history: string[]; recorded: boolean }

export const CITIES = ["Bangalore", "Mumbai", "Delhi", "Goa", "Chennai", "Singapore", "Dubai", "Lisbon"];
export const KINDS = ["conference", "workshop", "incentive", "offsite"];
export const BUYERS = ["corporate", "association", "agency"];
export const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

export const FORM_WORDS: Record<BookingVenue["form"], string> = {
  id: "from this venue's own proposals",
  properties: "from venues like it (type, price, size): it has few proposals of its own",
};

export const percent = (p: number) => `${Math.round(p * 100)} %`;
export const extraName = (key: string) => key.replace(/_/g, " ");
