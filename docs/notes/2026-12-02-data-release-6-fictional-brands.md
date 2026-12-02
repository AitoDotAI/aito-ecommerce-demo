# Data release 6: fictional brands (DRAFT)

Prepared 2026-12-02. Until release 5, the PetNord demo sold products under fourteen real pet-food and pet-supply brand
names next to its own house label, PetNord. A demo that invents sales, reviews and complaints should not attach them to
real companies, so release 6 replaces every real brand with a fictional one. The house label stays.

**The name table is a draft.** The fictional names in `data/rebrand.py` have not yet been checked against the EU and
Finnish trademark registers. That check, and the go-ahead to cut and publish the release, belong to the project owner.
Do not cut or pin a release with this table before then.

## What changes

- Every brand name, and every product name that starts with one, in the generated tables (`data/*.json`,
  `data/answer_key/`) and in everything derived from them (precomputed views, evidence, agent runs, customer profiles,
  the trial release). Numbers, row counts and ids do not change: only strings do.
- The generator draws with the new names (`data/generate_fixtures.py`). A regeneration is to be checked byte for byte
  against release 5 written through the mapping; a match shows that no draw depends on a name. Result (2026-12-02):
  every tracked file byte-identical. A first run differed in the order of `favorite_brands` only (draw order, which the
  mapping had re-sorted); the mapping now re-sorts only the lists whose producer sorts them.
- `data/customer_profiles/summary.json` orders its ranking variables by brand name, so it was rewritten by its own
  offline producer (`scripts/generate_customer_profiles.py`): the same values in the new names' order.
- Source, tests, frontend and these docs use the new names.
- The judged search sets (`data/search_eval/queries.json`, `queries_heldout.json`) had brand queries and brand
  misspellings. Those were re-authored by hand for the new names, with the same strata and intent. Each file says so,
  and search results on release 6 are not comparable with earlier ones.

## What does not change

- Git history keeps the real names in earlier commits and earlier versions of every file. Rewriting the history of a
  public repository is a separate decision, not part of this release.
- `data/rebrand.py` and its test list the real names on purpose: the release is checked by scanning every written file
  for them (check B1), and a release with any survivor fails.

## Known residuals

- Screenshots and teaser images made on release 5 show real brands. They are re-captured after release 6 is loaded
  (board ticket td-20261202122855555837 for `assets/teaser-3b`).
- Three recorded assistant conversations (`data/ask_conversations/`) quote real brands in the model's own answers. Their
  handling (re-record on release 6, or edit with a note) is not decided yet; until it is, they are left out of this
  change.
