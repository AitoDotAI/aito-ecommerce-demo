<!-- Check seeds 101-103, properties form, v2.14.3 873ba6a789 local engine. Run once; nothing was tuned on them. Bars as in BAR.md. -->

## Seed 101
# Evaluation: 1075 held-out requests, 64 venues

## Predictor: properties

- M1 hit@3 0.846 (best baseline B3 0.625, random 0.417; 1071 requests); bar: >= baseline + 0.10 and >= random + 0.10 -> PASS
- M1b first choice's truth P 0.321 (best baseline 0.240, best possible 0.369); closes 63% of the gap; bar: >= 50% -> PASS
- M2 mean Spearman 0.800 over 1062 requests with >= 3 candidates
- M3 Brier 0.1587 against the constant rate 0.1623 (2121 held-out proposals) -> PASS
- M4 rarely proposed venues: hit@3 0.906 (best baseline 0.554, random 0.388; 202 requests)
- M5 new venues (<= 5 proposals): Spearman between model P and truth P, pooled over 741 (request, new venue) pairs: 0.901 (95 % interval 0.882 to 0.914); bar (b) >= 0.5 over the three check seeds together
- M9 extras precision@3 2.53 of 3 over 1075 requests (most-popular-extras baseline 1.87); bar: +0.5
- M6 P at 100 vs 101 people: largest step 0.0047 (bar 0.02), largest one-person step 0.0135 (bar 0.05); 144 candidate rows
- M7 rating: largest gap between terciles in (model - truth) 0.0251 (bar 0.02)
- M8 rain: |model drop - truth drop| October vs January, outdoor candidates in Bangalore: 0.057 over 574 (bar 0.07)


## Seed 102
# Evaluation: 1075 held-out requests, 64 venues

## Predictor: properties

- M1 hit@3 0.916 (best baseline B2 0.602, random 0.406; 1075 requests); bar: >= baseline + 0.10 and >= random + 0.10 -> PASS
- M1b first choice's truth P 0.319 (best baseline 0.235, best possible 0.368); closes 63% of the gap; bar: >= 50% -> PASS
- M2 mean Spearman 0.778 over 1071 requests with >= 3 candidates
- M3 Brier 0.1769 against the constant rate 0.1573 (2118 held-out proposals) -> MISS
- M4 rarely proposed venues: hit@3 0.829 (best baseline 0.253, random 0.397; 170 requests)
- M5 new venues (<= 5 proposals): Spearman between model P and truth P, pooled over 480 (request, new venue) pairs: 0.782 (95 % interval 0.737 to 0.823); bar (b) >= 0.5 over the three check seeds together
- M9 extras precision@3 2.54 of 3 over 1075 requests (most-popular-extras baseline 1.77); bar: +0.5
- M6 P at 100 vs 101 people: largest step 0.0071 (bar 0.02), largest one-person step 0.0075 (bar 0.05); 153 candidate rows
- M7 rating: largest gap between terciles in (model - truth) 0.0517 (bar 0.02)
- M8 rain: |model drop - truth drop| October vs January, outdoor candidates in Bangalore: 0.057 over 428 (bar 0.07)


## Seed 103
# Evaluation: 1075 held-out requests, 64 venues

## Predictor: properties

- M1 hit@3 0.914 (best baseline B3 0.683, random 0.428; 1075 requests); bar: >= baseline + 0.10 and >= random + 0.10 -> PASS
- M1b first choice's truth P 0.327 (best baseline 0.266, best possible 0.372); closes 58% of the gap; bar: >= 50% -> PASS
- M2 mean Spearman 0.741 over 1068 requests with >= 3 candidates
- M3 Brier 0.1682 against the constant rate 0.1549 (2088 held-out proposals) -> MISS
- M4 rarely proposed venues: hit@3 0.835 (best baseline 0.617, random 0.417; 133 requests)
- M5 new venues (<= 5 proposals): Spearman between model P and truth P, pooled over 446 (request, new venue) pairs: 0.835 (95 % interval 0.799 to 0.862); bar (b) >= 0.5 over the three check seeds together
- M9 extras precision@3 2.55 of 3 over 1075 requests (most-popular-extras baseline 1.83); bar: +0.5
- M6 P at 100 vs 101 people: largest step 0.0027 (bar 0.02), largest one-person step 0.0089 (bar 0.05); 136 candidate rows
- M7 rating: largest gap between terciles in (model - truth) 0.0452 (bar 0.02)
- M8 rain: |model drop - truth drop| October vs January, outdoor candidates in Bangalore: 0.052 over 781 (bar 0.07)


