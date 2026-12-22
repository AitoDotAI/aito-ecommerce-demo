# Every screen a decision: proposals for Antti (22.12.2026, shopify-a)

**Why.** The board rule (22.11) is "every screen a decision", and it is item 2(b) of the Ambientia completeness checklist (`ai/org/ambientia-completeness-checklist-2026-12-22.md`).

**Status.** Proposals only, no code. Antti picks on Sunday 27.12, and the build starts Monday.

**For each screen with no stated decision:**
- **(a)** the decision a shop owner or an agency makes there, with a one-line mock-up of the card's action; or
- **(b)** drop it from the demo path, or move it under a "How it works" group.

**Notation.**
- Effort: **S** about half a day, **M** 1–2 days, **L** 3+ days. One agent, fail-first, reviewed.
- Numbers in the mock-ups are illustrative, not measured.
- A threshold or a published number in a card is Antti's to set.
- The screens that already carry a decision (Product, Supply, Retention, Shopkeeper, Experiments, Review triage) are not listed.

## aito-ecommerce-demo: the screens with no stated decision

### Patterns (`/patterns`): (a) a cross-sell placement
What goes with what (`_relate` lifts with intervals). The owner's decision is **where to show a pairing**.
```
Dental treats sell with Dog dry food 3.2× more often than chance (2,044 baskets)   [Show as "goes with" on Dog dry food →]
```
- The action opens Product with the pairing prefilled. In the sandbox it writes the "goes with" rule.
- The Baskets and Search words sections become supporting evidence under the card.
- **M**, because the sandbox write is new.

### Reviews (`/reviews`): (a) which bad experiences to answer first
Stars, reviews and NPS against what customers do next, and the reply effect. The decision is **which reviews to reply to, or which products to fix**.
```
14 customers stopped buying after a ≤2★ review of Grain-free kibble 2 kg; replied reviews churn less   [Reply first: open these in Review triage →]
```
- It links to Review triage, which already decides who takes it.
- **S**: the data is there, so this is a ranked card plus a link.

### Acquisition (`/acquisition`): (a) which source to grow
Each source's conversion and its 6-month retention. The decision is **where the next marketing euro goes**.
```
Organic converts 3 % and keeps 21 %; Paid search converts 4 % and keeps 9 %   [Rank sources by customers who stay →]
```
- There is no spend data, so the card ranks sources by customers kept, **not** by return on spend.
- A per-source spend field would turn it into a budget decision. That is a data question for Antti.
- **S**.

### Analytics (`/customers`): (b) move under "Explore"
A segment builder with KPIs, journeys and feedback. It's a tool for exploring, not a screen that ends in a decision. The decision it would feed, "target this segment", already exists on Retention.
- Move it to an "Explore" group beside Patterns' raw sections, with a link "act on a segment → Retention".
- **S**.

### Product filling (`/product-filling`): (a) accept predicted fields
Five fields predicted from a name and brand, each with its `$why`. The decision is **which missing catalogue fields to accept**.
```
38 products are missing weight_kg; Aito predicts it for 31 at or above the confidence bar   [Review and accept in sandbox →]
```
- The confidence bar is a threshold, so it's Antti's.
- Accepting writes in the sandbox only.
- **M**.

### Query patterns (`/query-patterns`): (b) move under "How it works"
One runnable call per Aito endpoint. It's for an agency's developers, not an owner.
- Keep it, but under "How it works", away from the owner views.
- **S**.

### Evidence (`/evidence` and its four pages): (b) "How we know", with one change
Evidence pages back claims; they are not decisions. Group them under "How we know":
- **Business reorders** (real UCI data) stays as the demo's close.
- **Personalised search** measures the old Smart Search query, not the search the Shop ships (`docs/notes/2026-10-24-site-review.md`). Relabel it "the earlier search", or re-measure the shipped query. The re-measure is **M** and needs a judged run.
- **Search relevance** and **Model checks** stay as they are.
- **S** for the grouping and the relabel.

### Feedback patterns (`/feedback-patterns`): (b) drop from the demo
A prototype, linked only from Analytics. Remove the link until it carries a decision.
- **S**.

### Shop (`/shop`): no change
This is the shopper side. Its "decision" is the shopper's. Label it "The storefront" so it isn't read as an owner view.
- **S**.

**Total:**
- **Option (a) everywhere it's proposed** (Patterns, Reviews, Acquisition, Product filling): about 5–6 days.
- **The (b) moves and labels:** about 2 days.
- **Minimum for Ambientia:** all the (b)s, plus Reviews and Acquisition, about 3 days. That leaves Patterns and Product filling at their current "explore" level, labelled as such.

## aito-shopify: what a real-shop demo should hide rather than show as unavailable

On a real shop today:
- **work:** Catalogue, Tag suggestions, Data requests and Data export;
- **work reduced:** Searches (needs the render log on), Stuck on the shelf and Product filling;
- **show "X is not available for this shop yet":** about 25 others, because they read tables or music-shop columns that only the demo shop has.

**Proposal:** a real shop's navigation lists only what works on it, plus a short "Coming with your data" section that says what each hidden page needs. A page of "not available" notices reads as broken to an agency.

| Group | Pages | On a real shop | Why |
|---|---|---|---|
| Works | Catalogue, Tag suggestions, Data requests, Data export | **show** | real-ok |
| Works reduced | Searches, Stuck on the shelf, Product filling | **show** with the reduced scope stated | real-shop-aware |
| Needs order history (comes with the export or ingest) | Overview, Baskets, Who buys what, Purchase Explorer, Stock, Forecast | **hide**; list under "Coming with your data: order history" | read purchases/stock the real shop will have once its orders are loaded |
| Needs the impressions log | Product, Offer what-if, Price response, Margin by product, Patterns, Segments, Acquisition, Reviews, Review triage | **hide**; list under "Coming with your data: showings (render log, consented)" | read impressions or product_states |
| Needs customer-level consent (the gate) | Customers, Retention | **hide**; list under "Coming with your data: customer-level, after the identity pick (#69) and the threshold (td-20261222122637302934)" | customer-level pages |
| Demo tooling | Open the shop (preview), Model checks, Playground, Markdown (UNREADY) | **hide** | demo or developer only |
| Destructive on purpose | Sync Store (deletes every product) | **hide**, and keep refusing on a real shop | already refused (td-20261109183231039924) |
| Off until EU endpoint | Ask the store | **hide** (already hidden unless configured, and refused for a real shop by #536) | Antti, Azure EU |

**Effort for the Shopify side: M** (1–2 days).
- `navPages` in core `admin-pages.js` already has the page list. Filter it by the shop kind (`realShop`), and add a "Coming with your data" panel built from the same classification the real-shop test holds (`app/test/admin-real-shop.test.js`).
- Fail-first test: a real shop's nav holds exactly the "show" rows.

## Decisions for Antti (Sunday)
1. Which ED screens get (a) and which get (b). The proposal above, or the minimum set for Ambientia.
2. The confidence bar for accepting predicted fields (Product filling), if (a).
3. Whether Acquisition should wait for per-source spend data to become a budget decision.
4. The Shopify real-shop nav: hide with "Coming with your data" (proposed), or keep the "not available" notices.
