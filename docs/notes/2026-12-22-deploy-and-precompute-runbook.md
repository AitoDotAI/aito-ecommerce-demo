# Runbook: refresh the snapshots and deploy the ecommerce demo past 1c192ec (for Antti)

- **Status:** prepared 22.12.2026 by shopify-a. **Nothing in this runbook has been run.** Every step is Antti's, or an operator's with his typed OK.
- **Belongs to:** step 3e of the demo security deploy, td-20261222142927478883 (the ordered runbook across the demos).
- **Why:**
  - ecommerce.aito.ai is pinned at **1c192ec** (#214). Everything merged since is not live: #215, #216, #218–#224, #226 and #228. The decision cards #229 and #230 are drafts that wait for Antti's pick; if picked, merge them first.
  - The committed snapshots predate `saved_at`. Since #220 and #223, a view served from its saved snapshot while Aito fails says so. Until the snapshots are refreshed, that notice can only say "its date was not recorded".

## Before you start
- [ ] Antti's OK for this deploy. Not 08–10 Helsinki; night preferred (the same window as td-20261222142927478883 step 4).
- [ ] The release env is `experiments-data` (`data/release-env.json`). Confirm that the deployed demo's `AITO_ENV` in aito-demo-server's `demos.config.yaml` matches it. If not, stop: the snapshots would be computed on other data than the demo serves.
- [ ] Decide on #229 and #230 (merge or close) and on #225 (the 3.17× sheet number). Then note the main sha to deploy: `git -C aito-ecommerce-demo rev-parse origin/main` (6c93e64 at the time of writing, before any of those).
- [ ] The ecommerce credentials: the key is read from the **`AITO_API_KEY`** environment variable, as for any `./do` verb (set in the shell, or in the project's dotenv file). **Never paste the key** into a command line, this runbook, a PR or a log. Step A1 needs only a read key. Step D needs a **read-write** key; with a read-only one, D's Aito write is skipped and says so.

## A1. Refresh the committed snapshots only (before the deploy; no live impact, nothing written to Aito)
ADR 0035: compute on the release env, and file the result under master's namespace. **Files only**: the Aito rows the live demo reads stay as they are until step D, so a rollback before D has the old snapshots intact.

```
cd aito-ecommerce-demo && git checkout <main sha> && git pull --ff-only
AITO_ENV=experiments-data ./do precompute --as master --files-only
```

**Expected output:**
- the target line, then `computed on env: experiments-data; written as env: master`;
- four lines, one per view (demand, retention, supply, overview): `snapshot: <view> (<ms> ms, <n> timed calls)  [files only]`.
- Retention scores every active customer, so expect minutes, not seconds.

**Check the result:**
```
git status --short data/precomputed/v2-master/        # the four .json files modified, nothing else
python3 -c "import json; [print(v, json.load(open(f'data/precomputed/v2-master/{v}.json')).get('saved_at')) for v in ('demand','retention','supply','overview')]"
uv run python -m pytest -q tests/test_precompute_store.py tests/test_snapshot_fallback_visible.py
```
- Each view should print today's date. The tests should pass, including `test_the_committed_supply_snapshot_has_the_keys_the_guard_asks_for`.
- Commit **only** those four files, in a PR titled "Snapshots: refresh on experiments-data, with saved_at". The diff is data: the numbers move with the release, which is expected. Merge on green and note the new main sha.

## B. Deploy (step 3e of td-20261222142927478883)
1. In aito-demo-server, bump the **ecommerce** ref in `demos.config.yaml` from 1c192ec to the main sha from step A.
   - `PUBLIC_DEMO` and `CORS_ORIGINS` are already set, so no config change is needed.
   - Run `npm test` and the validator: 0 errors.
2. Deploy with the rest of the security runbook: `aito-cloud envs/demos/deploy.sh deploy --ref <demo-server sha> --submit`.

## C. Verify (read-only; no load test)

| Check | Expected |
|---|---|
| `GET https://ecommerce.aito.ai/api/version` | the deployed build's sha |
| `GET https://ecommerce.aito.ai/api/health` | `aito_connected: true`; `snapshot_fallbacks: {"served": 0, "serving_saved": []}`; `cache_aito_failures` with read and persist failures at 0 |
| Overview, Supply, Retention load | **no** "Showing a saved snapshot …" notice (Aito is up) |
| The sidebar | "The storefront", "Run the shop", "Explore" (Analytics), "Operate", "How we know" with "How it works" (#228) |
| The browser console on any page | no 404 (the tab icon, #226) |
| The product sheet PDF and the teaser | no "€1,354 / 45× ROI", "~30 ms" or 98 % confidences (#224) |

## D. Only after C passes: write the refreshed snapshots to Aito
```
AITO_ENV=experiments-data ./do precompute --as master
```
- Same expected output as A1, but **without** `[files only]`, and with **no** `[Aito write skipped: …]`. That suffix means the key in `AITO_API_KEY` is read-only, or Aito refused the write; fix the key and run it again.
- This overwrites the `v2@master|<view>` rows in `experiments-data`'s `precompute_entries`, which the live demo reads first.
- The committed JSON it rewrites should equal A1's apart from timings. Don't commit it unless the numbers changed, which they would only if the data did.

## Rollback
- **Before D** (C failed): redeploy the previous aito-demo-server sha, which pins ecommerce back to 1c192ec. The Aito snapshot rows were never touched, so the old demo serves exactly what it served before. The refreshed committed JSON on main only adds `saved_at`, which the old code ignores (it reads `data` and `timings`).
- **After D:** the old code reads the new rows without trouble (the same wrapper, one extra key). To go back to the old numbers too, run `./do precompute --as master` on the old commit.
- If a page misbehaves after the deploy but `/api/health` shows `snapshot_fallbacks.serving_saved` non-empty, Aito is failing, not the deploy. The saved snapshot is being served, and labelled, as designed.
