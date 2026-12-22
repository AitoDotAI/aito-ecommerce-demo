# What a "bought last order" card should explain (options for Antti)

Ticket: td-20261222120123095984. Filed by the CPO after #215. Status: **options only, no code. Antti picks.**

The numbers in the mock-ups (45 %, 2 %, ×0.04, ×1.6) are illustrative, not measured.

## Where we are

The Shop grid ranks products with `_recommend` asked as "not just bought". A product from the shopper's last order is then asked again with `_predict purchased` and `just_bought: true` (`src/shop_ranking.py`, `ranked_items`), and its card shows that second number.

Since #215 (merged 04c99ce), such a card carries **no reason chips**. Its chips came from the first question's `$why`, and they explained a number the card no longer shows. Its "?" popover gives the plain explanation of what the percentage means, not a `$why` chain. What a re-asked card shows today:

```
┌──────────────────────────────┐
│ [image]                      │
│ Grain-free dry food 2 kg     │
│ €24.90  ★ 4.4                │
│ ▓░░░░░░░░░  2 % buy it when shown (?)│
│ Bought last order: 45 % → 2 %│   ← red
│                              │   ← no reason chip
│ [Add to cart]  [Details]     │
└──────────────────────────────┘
```

The red line already tells the shopper that the drop comes from having bought the product, but the card does not say why in Aito's terms. Below are the options, with what each card would say.

## Option A: keep it as it is (the state since #215)

As above. The red line is the explanation, and no Aito reason is shown.

- **For:** costs nothing. Nothing on the card claims more than is known.
- **Against:** the one card where Aito did something interesting (it learned that a household does not rebuy the same food a week later) is the one card with no reason. In a demo, that is the moment to point at.

## Option B: a fact chip, not an Aito reason

Add one chip that states the fact the re-ask rests on. It carries no number and no `$why`:

```
│ ▓░░░░░░░░░  2 % buy it when shown (?)│
│ Bought last order: 45 % → 2 %│
│ ⟲ You bought this last order │   ← a fact, styled like ★ and the offer
```

- **For:** true by construction (it is the condition the re-ask set), cheap, and it reads naturally. It matches how the card already shows facts (stars, offer) beside Aito's reasons.
- **Against:** it says *what*, not *how much*. The red line already carries the "how much" (45 % → 2 %), so in practice little is lost.
- **Work:** frontend only. One chip when `p_if_new` is set. No query change.

## Option C: explain the re-asked number with its own `$why`

Ask the re-ask with `select: ['$p', '$why']` and read the card's reasons and its popover from **that** `$why`. The card could then show the lift of having just bought it, plus the other factors of the new number:

```
│ ▓░░░░░░░░░  2 % buy it when shown (?)│   ← (?) opens the re-ask's own $why chain
│ Bought last order: 45 % → 2 %│
│ Just bought it  ×0.04        │   ← Aito's lift of just_bought: true
│ Fits your pets  ×1.6         │   ← the other factors of the NEW number
```

- **For:** the most honest, and the most Aito-like: every number on the card comes from the question that produced it. The ×0.04 is what Aito learned about repurchase, which makes a good demo moment.
- **Against:**
  1. `_predict`'s `$why` is not `_recommend`'s shape. `shop_reasons.reasons_for` reads `_recommend`'s `hitPropositionLift` of the product itself, and `has_own_lift` and the label mapping would need a reader for the `_predict` shape, probed on the engine first.
  2. A lift **below 1** ("×0.04") is new on these chips. Today `MIN_REASON_LIFT` shows only reasons that raise the odds, so how a lowering reason reads to a shopper is a wording decision.
  3. ADR 0044 still applies: the new reader must drop any factor on the customer's own fields, as `_names_the_customers_own_fields` does today, and the `test_no_ranking_query_conditions_on_sex` guard must cover the new body.
  4. It changes what a card shows, so it needs a CPO review. Under this repository's CLAUDE.md it also needs a `./do verify` report, and that step is not wired yet (the merge hold since 22.12).
- **Work:** query body (+ `select $why`), a reader with fail-loud tests (the existing "every card unreadable" rule applies), frontend chips for a lowering lift, popover wiring.

## Option D: do not show just-bought products in the grid at all

Drop a re-asked product whose number falls below a threshold, instead of showing it low.

- **For:** a cleaner grid.
- **Against:** it hides the very behaviour the demo can show, and it adds a threshold, which is Antti's call. **Not recommended.** It is listed for completeness.

## Recommendation

- **B now:** it is small, true and needs no engine work.
- **C later**, if the demo script wants to point at Aito learning repurchase timing. Probe the `_predict` `$why` shape on the engine first and decide the wording of a lowering lift before building it.
- A stays acceptable meanwhile. #215 already removed the only wrong thing (reasons that explained a different number).

## Decisions for Antti

1. Which option: A, B, C (or B now and C later)?
2. If C: how a lift below 1 should read on a chip (for example "×0.04" or "much less likely: just bought").
