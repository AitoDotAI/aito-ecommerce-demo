<!-- Development run on seed 42 (v2.14.3 source build 873ba6a789, local engine, generated data). This is where the page's form was chosen.
First run, before crossed keys: M1b missed (35-39 % of the gap) and extras tied the most-popular baseline (1.82 of 3); both came from
interactions that Aito cannot see across separate columns, so crossed keys (booking_demo/crossed.py) were added. Seeds 101-103 are
the check and do not choose. -->

# Evaluation: 1074 held-out requests, 64 venues

## Predictor: id

- M1 hit@3 0.924 (best baseline B3 0.718, random 0.441; 1071 requests); bar: >= baseline + 0.10 and >= random + 0.10 -> PASS
- M1b first choice's truth P 0.352 (best baseline 0.307, best possible 0.391); closes 54% of the gap; bar: >= 50% -> PASS
- M2 mean Spearman 0.729 over 1055 requests with >= 3 candidates
- M3 Brier 0.1568 against the constant rate 0.1674 (2080 held-out proposals) -> PASS
- M4 rarely proposed venues: hit@3 0.849 (best baseline 0.647, random 0.437; 139 requests)
- M5 new venues (<= 5 proposals): Spearman between model P and truth P, pooled over 785 (request, new venue) pairs: 0.779 (95 % interval 0.749 to 0.806); bar (b) >= 0.5 over the three check seeds together
- M9 extras precision@3 2.71 of 3 over 1074 requests (most-popular-extras baseline 1.82); bar: +0.5
- M6 P at 100 vs 101 people: largest step 0.0064 (bar 0.02), largest one-person step 0.0086 (bar 0.05); 139 candidate rows
- M7 rating: largest gap between terciles in (model - truth) 0.0108 (bar 0.02)
- M8 rain: |model drop - truth drop| October vs January, outdoor candidates in Bangalore: 0.057 over 429 (bar 0.07)

## Predictor: properties

- M1 hit@3 0.941 (best baseline B3 0.718, random 0.441; 1071 requests); bar: >= baseline + 0.10 and >= random + 0.10 -> PASS
- M1b first choice's truth P 0.359 (best baseline 0.307, best possible 0.391); closes 62% of the gap; bar: >= 50% -> PASS
- M2 mean Spearman 0.808 over 1055 requests with >= 3 candidates
- M3 Brier 0.1638 against the constant rate 0.1674 (2080 held-out proposals) -> PASS
- M4 rarely proposed venues: hit@3 0.892 (best baseline 0.647, random 0.437; 139 requests)
- M5 new venues (<= 5 proposals): Spearman between model P and truth P, pooled over 785 (request, new venue) pairs: 0.913 (95 % interval 0.900 to 0.925); bar (b) >= 0.5 over the three check seeds together
- M9 extras precision@3 2.71 of 3 over 1074 requests (most-popular-extras baseline 1.82); bar: +0.5
- M6 P at 100 vs 101 people: largest step 0.0064 (bar 0.02), largest one-person step 0.0087 (bar 0.05); 139 candidate rows
- M7 rating: largest gap between terciles in (model - truth) 0.0063 (bar 0.02)
- M8 rain: |model drop - truth drop| October vs January, outdoor candidates in Bangalore: 0.048 over 429 (bar 0.07)

## Predictor: mean

- M1 hit@3 0.943 (best baseline B3 0.718, random 0.441; 1071 requests); bar: >= baseline + 0.10 and >= random + 0.10 -> PASS
- M1b first choice's truth P 0.361 (best baseline 0.307, best possible 0.391); closes 64% of the gap; bar: >= 50% -> PASS
- M2 mean Spearman 0.791 over 1055 requests with >= 3 candidates
- M3 Brier 0.1569 against the constant rate 0.1674 (2080 held-out proposals) -> PASS
- M4 rarely proposed venues: hit@3 0.892 (best baseline 0.647, random 0.437; 139 requests)
- M5 new venues (<= 5 proposals): Spearman between model P and truth P, pooled over 785 (request, new venue) pairs: 0.871 (95 % interval 0.852 to 0.886); bar (b) >= 0.5 over the three check seeds together
- M9 extras precision@3 2.71 of 3 over 1074 requests (most-popular-extras baseline 1.82); bar: +0.5
- M6 P at 100 vs 101 people: largest step 0.0064 (bar 0.02), largest one-person step 0.0087 (bar 0.05); 139 candidate rows
- M7 rating: largest gap between terciles in (model - truth) 0.0059 (bar 0.02)
- M8 rain: |model drop - truth drop| October vs January, outdoor candidates in Bangalore: 0.046 over 429 (bar 0.07)

## Predictor: auto

- M1 hit@3 0.932 (best baseline B3 0.718, random 0.441; 1071 requests); bar: >= baseline + 0.10 and >= random + 0.10 -> PASS
- M1b first choice's truth P 0.359 (best baseline 0.307, best possible 0.391); closes 62% of the gap; bar: >= 50% -> PASS
- M2 mean Spearman 0.744 over 1055 requests with >= 3 candidates
- M3 Brier 0.1569 against the constant rate 0.1674 (2080 held-out proposals) -> PASS
- M4 rarely proposed venues: hit@3 0.878 (best baseline 0.647, random 0.437; 139 requests)
- M5 new venues (<= 5 proposals): Spearman between model P and truth P, pooled over 785 (request, new venue) pairs: 0.913 (95 % interval 0.900 to 0.925); bar (b) >= 0.5 over the three check seeds together
- M9 extras precision@3 2.71 of 3 over 1074 requests (most-popular-extras baseline 1.82); bar: +0.5
- M6 P at 100 vs 101 people: largest step 0.0064 (bar 0.02), largest one-person step 0.0086 (bar 0.05); 139 candidate rows
- M7 rating: largest gap between terciles in (model - truth) 0.0268 (bar 0.02)
- M8 rain: |model drop - truth drop| October vs January, outdoor candidates in Bangalore: 0.053 over 429 (bar 0.07)

