# Verification: Business reorders counts products only

- **Date:** 2026-12-31. **Branch:** `fix/reorders-goods-only` (#273).
- **Pass:** real Chrome against the real page and backend on loopback, with the public Online Retail II data (603,034 invoice lines) in a local Aito engine, build `2.12.2-dev+095f0b600935`. No stubbed answers. The script is `business-reorders-goods-only/check.cjs`, the page is in `business-reorders-goods-only/page-1600.png`.

## What changed
- Postage, carriage, fees, corrections, samples and test products are left out of the suggested order, of the size of the next order and of Bought together. The page names the kinds left out.
- Each suggestion has a rank and a reason ("In 1 of their 2 earlier orders", "New to them") instead of a figure like 0.4 %.
- The claim: 29 % against 15 % (was 31 %, with postage counted).

## Scenarios (20 checks, all pass)
| Checks | Scenario |
|---|---|
| 1-4 | The claim word for word; "nothing was retrained"; the old 31 % is gone; no share under 1 % is shown |
| 5-11 | Six buyers offered; each gets ten products, none of them a fee, ranks in order |
| 12-13 | Picking another buyer changes the address; Back returns to the first |
| 14-15 | Bought together answers for a common product and names no fee |
| 16 | An unknown buyer: a message and a way back |
| 17 | A phone (390 px): no sideways scroll |
| 18-20 | Only this machine was asked; no script error; no server error |

## What this pass can and cannot say
- It checks the page, not the claim. The claim's count (181 and 98 of 633 buyers) is checked by `./do uci-check` and the tests of #273.
- Speed was not measured. The picture was taken with the first-visit tour closed, and with the development badge and the "ms per call" badge hidden: that figure was a laptop's.
- Only Chrome was tried, and no screen reader.
