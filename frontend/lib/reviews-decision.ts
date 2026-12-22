/**
 * Reviews' decision (docs/notes/decision-per-screen-proposals.md, option (a)): which bad experiences to answer first. Read only from the page's own
 * numbers: the reply effect (`/api/reviews/reply-effect`, its verdict from its own 95 % interval) and the churn section's lift of having written a
 * negative review. Replying is recommended only when the interval says fewer leave; a tie recommends nothing. No new number is computed beyond
 * the two churn shares the counts give.
 */
import type { ReviewsReplyEffect, ShopLiftRow } from "./types";

export interface ReviewsDecision {
  kind: "act" | "warn" | "none";
  decision: string;
  impact: string;
  href: string | null;   // where to act: Review triage takes the reviews
}

const pct = (part: number, whole: number) => `${Math.round((100 * part) / Math.max(whole, 1))} %`;
const x = (v: number) => (Math.round(v * 100) / 100).toString();

export function reviewsDecision(churnRows: ShopLiftRow[], reply: ReviewsReplyEffect): ReviewsDecision {
  const negative = churnRows.find((r) => r.field === "had_negative_review" && r.value === "true");
  const negativeLine = negative && negative.interval_low > 1
    ? ` Customers who wrote a negative review leave ${x(negative.lift)}× as often (${x(negative.interval_low)}–${x(negative.interval_high)}).`
    : "";
  const shares = `${pct(reply.replied_churned, reply.replied_months)} of customer-months with a replied negative review were followed by churn, against ${pct(reply.unreplied_churned, reply.unreplied_months)} without a reply`;
  const ratio = `×${x(reply.risk_ratio)} (95 % interval ${x(reply.interval_low)}–${x(reply.interval_high)})`;
  if (reply.verdict === "fewer leave") {
    return { kind: "act", decision: "Reply to negative reviews first",
      impact: `When the shop replies, fewer customers leave: ${shares}, ${ratio}.${negativeLine}`, href: "/review-triage/" };
  }
  if (reply.verdict === "more leave") {
    return { kind: "warn", decision: "Replies are not keeping customers",
      impact: `After a reply more customers leave: ${shares}, ${ratio}. Look at how replies are written before replying more.${negativeLine}`, href: null };
  }
  return { kind: "none", decision: "No reply rule yet",
    impact: `The data doesn't show whether replying changes who leaves: ${shares}, ${ratio}, a tie.${negativeLine}`, href: null };
}
