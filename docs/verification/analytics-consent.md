# Usage analytics only on the production host, only after a yes (24.12.2026)

**Decision:** Antti 24.12, item 89 (td-20261224211038864055). **Before:** the GA4 script was in the root layout for every visitor on every host,
localhost included, and sent page views to Google (region1.analytics.google.com, stats.g.doubleclick.net) before anyone was asked; seen in the
fonts check for #251. Amplitude was already off on localhost but started on a production host without asking.

**Now:** `frontend/lib/analytics-gate.ts` decides. GA4 and Amplitude load only when all three hold: a production host (not localhost, 127.x,
::1, 0.0.0.0, or a `.local`, `.localhost`, `.test`, `.invalid` or `.example` name), not a bot or headless browser, and the visitor said
**Allow** in the prompt (`components/shell/ConsentPrompt.tsx`; stored as `ecom.analyticsConsent` in localStorage). The layout loads no
analytics script; the GA4 script is added by `loadGtag` only after the yes. Blocked storage counts as no choice. The two answers look the same.

![The prompt on a production-like host](analytics-consent/prompt.png)

## Checks

- `node --test frontend/tests/analytics-consent.test.mts`: 13 pass (the rules; no page or layout names the GA4 host; a built export's HTML has
  no GA4 script tag). In CI.
- `frontend/scripts/analytics-consent-verify.cjs` in a real Chrome against the built export (opt-in, needs Chrome). A production-like host name
  is resolved by Chrome to the loopback server, and every request leaving it is recorded and aborted, so nothing reaches Google or Amplitude.
  10/10 pass, 24.12:

| Check | Result |
|---|---|
| localhost: no consent prompt | PASS |
| localhost: no analytics request, even with a stored yes | PASS |
| production host: the prompt shows | PASS |
| production host: no analytics request before a choice (two pages) | PASS |
| after No thanks: the prompt closes, is not shown again, nothing sent | PASS (3 checks) |
| before Allow: nothing sent | PASS |
| after Allow: the GA4 script is requested (aborted by the check) | PASS |
| after Allow: not asked again | PASS |

## Not covered

- The Amplitude key is not set in a local build, so the check proves Amplitude stays off only through the shared gate (unit tests), not by a
  recorded request.
- Analytics numbers drop to the visitors who say yes. A visitor who said yes cannot change their mind from the page yet (clearing site data
  does it).
- The wording of the prompt is not a legal review.
