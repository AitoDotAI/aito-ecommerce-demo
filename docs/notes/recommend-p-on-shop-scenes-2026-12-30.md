# Shop grid figures against the generator's true purchase chance (seed 42, local v2.14.3)

> **Status, 30.12.2026, later the same day.** A first held-out check (88 identity-grid cards and 82 pets-only cards, April held out, one engine, small bins) does **not** show the figures separating cards: observed purchase rates were flat at about 22-37 % whatever the shown figure. That contradicts "the shown figures sit at the observed pets-only rate" below for the high figures (78 % shown against 22 % observed on identity grids, 70 % against 36 % on pets-only). The scene tables below stand as what they are: the scene figures against counts for the same condition. A larger held-out check (per-impression outcomes, three methods, February to April each held out in turn) follows and will replace this paragraph.


True = mean over the customers who match the condition's pets (identity scene: Anna herself) of the generator's click x cart x purchase for the product when shown (data/generate_fixtures._impression_funnel, odds 1), weighted by how often that customer is shown the product and their visits. Not modelled: the cart's complement boost, offers/stock, placement. Variants ask the same ten products with the same where: 'as shown' (control), the pets and basket words cut to the first word each, and `"config":{"ai":"fast"}` (comparison only).


## S1 no identity, empty cart

Condition pets ['small_animal'] (84 matching customers); where keys ['context.customer.pets', 'context.basket_categories', 'just_bought', 'product_sku.pet_type']

| product | shown | true | as shown | one word | ai fast |
|---|---|---|---|---|---|
| PetNord Veggie Crunch Treats 100g, soft | 56 % | 25 % | 56 % | 50 % | 73 % |
| PetNord Fruit Drops Treats 100g, classic | 52 % | 25 % | 52 % | 50 % | 77 % |
| Trixie Hideout, small | 50 % | 11 % | 50 % | 52 % | 74 % |
| PetNord Hideout | 46 % | 10 % | 46 % | 37 % | 64 % |
| PetNord Fruit Drops Treats 100g, crunchy | 46 % | 25 % | 46 % | 46 % | 75 % |
| Trixie Hideout, medium | 46 % | 11 % | 46 % | 51 % | 62 % |
| PetNord Veggie Crunch Treats 200g, crunchy | 44 % | 25 % | 44 % | 32 % | 66 % |
| PetNord Veggie Crunch Treats 100g, classic | 38 % | 25 % | 38 % | 39 % | 56 % |
| PetNord Veggie Crunch Treats 200g, soft | 38 % | 25 % | 38 % | 22 % | 59 % |
| PetNord Fruit Drops Treats 200g | 36 % | 25 % | 36 % | 40 % | 56 % |

Mean shown 45.1 %, mean true 20.5 %; more than twice the truth: shown 5, one word 5, ai fast 10 of 10. Means: one word 42.0 %, fast 66.0 %.

## S2 identity + pets filter (default)

Condition pets ['small_animal'] (1 matching customers); where keys ['context.customer.pets', 'context.basket_categories', 'context.customer', 'just_bought', 'product_sku.pet_type']

| product | shown | true | as shown | one word | ai fast |
|---|---|---|---|---|---|
| PetNord Exercise Wheel | 63 % | 7 % | 63 % | 53 % | 98 % |
| PetNord Veggie Crunch Treats 100g, soft | 59 % | 33 % | 59 % | 45 % | 97 % |
| PetNord Veggie Crunch Treats 200g, soft | 52 % | 33 % | 52 % | 43 % | 63 % |
| Trixie Exercise Wheel | 51 % | 7 % | 51 % | 44 % | 95 % |
| Beaphar Mite Treatment | 44 % | 4 % | 44 % | 42 % | 13 % |
| PetNord Wooden Chew | 34 % | 7 % | 34 % | 39 % | 16 % |
| PetNord Mite Treatment, single | 31 % | 4 % | 31 % | 34 % | 53 % |
| Trixie Wooden Chew, medium | 31 % | 7 % | 31 % | 35 % | 28 % |
| PetNord Senior Guinea Pig Mix Food 12kg | 31 % | 10 % | 31 % | 38 % | 29 % |
| PetNord Veggie Crunch Treats 200g, crunchy | 30 % | 33 % | 30 % | 26 % | 81 % |

Mean shown 42.5 %, mean true 14.4 %; more than twice the truth: shown 7, one word 7, ai fast 9 of 10. Means: one word 40.0 %, fast 57.4 %.

## S3 no identity, hideout in cart

Condition pets ['small_animal'] (84 matching customers); where keys ['context.customer.pets', 'context.basket_categories', 'just_bought', 'product_sku', 'product_sku.pet_type']

| product | shown | true | as shown | one word | ai fast |
|---|---|---|---|---|---|
| PetNord Fruit Drops Treats 200g | 42 % | 25 % | 42 % | 40 % | 42 % |
| PetNord Fruit Drops Treats 100g, classic | 40 % | 25 % | 40 % | 50 % | 40 % |
| PetNord Fruit Drops Treats 100g, crunchy | 40 % | 25 % | 40 % | 46 % | 40 % |
| PetNord Hay Sticks Treats 500g, soft | 38 % | 19 % | 38 % | 4 % | 38 % |
| Trixie Hideout, medium | 36 % | 11 % | 36 % | 51 % | 36 % |
| PetNord Veggie Crunch Treats 200g, crunchy | 35 % | 25 % | 35 % | 32 % | 35 % |
| PetNord Veggie Crunch Treats 100g, classic | 35 % | 25 % | 35 % | 39 % | 35 % |
| PetNord Veggie Crunch Treats 100g, soft | 34 % | 25 % | 34 % | 50 % | 34 % |
| PetNord Veggie Crunch Treats 200g, classic | 30 % | 25 % | 30 % | 36 % | 30 % |
| PetNord Mite Treatment, single | 29 % | 6 % | 29 % | 4 % | 29 % |

Mean shown 36.0 %, mean true 20.9 %; more than twice the truth: shown 3, one word 3, ai fast 3 of 10. Means: one word 35.2 %, fast 36.0 %.

## Read this before the truth column

The "true" column is the generator's list-impression funnel at odds 1. The data's own pets-only counts disagree with it, so it is not the data's truth. Pets-only counts for the S1 and S3 products (impressions of customers declaring `small_animal`, placement other than buy_again), pooled over the ten: S1 47 bought / 101 shown = 46 %, S3 46 / 101 = 46 %. The shown means are 45 % and 36 %. So the shown figures sit at the observed pets-only rate; the funnel formula alone gives about 20 %, probably because the real sessions also scale the odds (landing intent, complements, states) and are not odds 1. Nothing here shows the word group doing it: one word each moves the mean by 1-3 points, and `ai: fast` raises it (66 % in S1). S2 (identity) has no observed rows for the condition and cannot be checked either way.

# Shown 'N % buy it when shown' beside real bought/shown, demo scenes (local seed 42, v2.14.3 873ba6a789)

Condition = the where the app sent, product-level keys removed (pets text, cart words, customer id when identity is on), plus the product; 'bought/shown' counts impressions rows. 'overall' = the product's own bought/shown with no condition.


## S1 Anna grid, as the demo script (no identity), empty cart

| product | shown p | bought/shown (same condition) | overall rate (n) |
|---|---|---|---|
| PetNord Veggie Crunch Treats 100g, soft | 56 % | 3/3 = 1.00 | 0.228 (57) |
| PetNord Fruit Drops Treats 100g, classic | 52 % | 1/1 = 1.00 | 0.25 (60) |
| Trixie Hideout, small | 50 % | 1/1 = 1.00 | 0.226 (31) |
| PetNord Hideout | 46 % | 1/3 = 0.33 | 0.238 (21) |
| PetNord Fruit Drops Treats 100g, crunchy | 46 % | 1/1 = 1.00 | 0.185 (54) |
| Trixie Hideout, medium | 46 % | 1/2 = 0.50 | 0.286 (42) |
| PetNord Veggie Crunch Treats 200g, crunchy | 44 % | 2/4 = 0.50 | 0.21 (62) |
| PetNord Veggie Crunch Treats 100g, classic | 38 % | 1/2 = 0.50 | 0.279 (43) |
| PetNord Veggie Crunch Treats 200g, soft | 38 % | 1/2 = 0.50 | 0.193 (57) |
| PetNord Fruit Drops Treats 200g | 36 % | 1/1 = 1.00 | 0.254 (67) |

## S2 Anna grid, default after #210 (identity, pets filter)

| product | shown p | bought/shown (same condition) | overall rate (n) |
|---|---|---|---|
| PetNord Exercise Wheel | 63 % | 0/0 | 0.15 (40) |
| PetNord Veggie Crunch Treats 100g, soft | 59 % | 0/0 | 0.228 (57) |
| PetNord Veggie Crunch Treats 200g, soft | 52 % | 0/0 | 0.193 (57) |
| Trixie Exercise Wheel | 51 % | 0/0 | 0.167 (42) |
| Beaphar Mite Treatment | 44 % | 0/0 | 0.095 (21) |
| PetNord Wooden Chew | 34 % | 0/0 | 0.12 (25) |
| PetNord Mite Treatment, single | 31 % | 0/0 | 0.161 (31) |
| Trixie Wooden Chew, medium | 31 % | 0/0 | 0.094 (32) |
| PetNord Senior Guinea Pig Mix Food 12kg | 31 % | 0/0 | 0.081 (62) |
| PetNord Veggie Crunch Treats 200g, crunchy | 30 % | 0/0 | 0.21 (62) |

## S3 Anna grid, no identity, Trixie Hideout small in the cart

| product | shown p | bought/shown (same condition) | overall rate (n) |
|---|---|---|---|
| PetNord Fruit Drops Treats 200g | 42 % | 0/0 | 0.254 (67) |
| PetNord Fruit Drops Treats 100g, classic | 40 % | 0/0 | 0.25 (60) |
| PetNord Fruit Drops Treats 100g, crunchy | 40 % | 0/0 | 0.185 (54) |
| PetNord Hay Sticks Treats 500g, soft | 38 % | 0/0 | 0.256 (39) |
| Trixie Hideout, medium | 36 % | 0/0 | 0.286 (42) |
| PetNord Veggie Crunch Treats 200g, crunchy | 35 % | 0/0 | 0.21 (62) |
| PetNord Veggie Crunch Treats 100g, classic | 35 % | 0/0 | 0.279 (43) |
| PetNord Veggie Crunch Treats 100g, soft | 34 % | 0/0 | 0.228 (57) |
| PetNord Veggie Crunch Treats 200g, classic | 30 % | 0/0 | 0.263 (38) |
| PetNord Mite Treatment, single | 29 % | 0/0 | 0.161 (31) |

## S4 Anna search 'hideout'

| product | shown p | bought/shown (same condition) | overall rate (n) |
|---|---|---|---|
| Trixie Hideout, medium | 46 % | 5/11 = 0.46 | 0.286 (42) |
| Trixie Hideout, small | 43 % | 3/6 = 0.50 | 0.226 (31) |
| PetNord Hideout | 37 % | 2/5 = 0.40 | 0.238 (21) |

## S4 Anna search 'guinea pig food'

| product | shown p | bought/shown (same condition) | overall rate (n) |
|---|---|---|---|
| Hill's Science Plan Puppy Beef Dog Food 150g | 28 % | 0/0 | 0.23 (87) |
| Orijen Chicken Dog Food 1kg, classic recipe | 24 % | 0/0 | 0.127 (63) |
| Eukanuba Large Breed Lamb Dog Food 150g | 24 % | 0/0 | 0.257 (101) |
| Eukanuba Turkey Dog Food 400g | 23 % | 0/0 | 0.233 (103) |
| Orijen Beef Dog Food 2kg | 21 % | 0/0 | 0.226 (53) |
| Eukanuba Puppy Lamb Dog Food 400g | 21 % | 0/0 | 0.218 (110) |
| Royal Canin Chicken Dog Food 2kg | 20 % | 0/0 | 0.178 (73) |
| Orijen Chicken Dog Food 12kg | 18 % | 0/0 | 0.175 (114) |
| PetNord Senior Guinea Pig Mix Food 12kg | 9 % | 2/19 = 0.10 | 0.081 (62) |
| PetNord Sensitive Guinea Pig Mix Food 7kg | 8 % | 2/23 = 0.09 | 0.085 (59) |

## S4 Anna search 'treat'

| product | shown p | bought/shown (same condition) | overall rate (n) |
|---|---|---|---|
| PetNord Fruit Drops Treats 200g | 52 % | 5/10 = 0.50 | 0.254 (67) |
| PetNord Fruit Drops Treats 100g, classic | 48 % | 5/10 = 0.50 | 0.25 (60) |
| PetNord Hay Sticks Treats 500g, soft | 47 % | 3/8 = 0.38 | 0.256 (39) |
| PetNord Bacon Treats 200g | 37 % | 0/0 | 0.614 (88) |
| PetNord Veggie Crunch Treats 500g | 34 % | 5/13 = 0.39 | 0.2 (65) |
| PetNord Puppy Cheese Treats 100g | 30 % | 0/0 | 0.427 (117) |
| Felix Tuna Sticks Treats 200g | 27 % | 0/0 | 0.333 (81) |
| PetNord Cheese Treats 500g, soft | 26 % | 0/0 | 0.376 (109) |
| PetNord Cheese Treats 200g | 25 % | 0/0 | 0.336 (116) |
| PetNord Liver Treats 200g | 23 % | 0/0 | 0.308 (117) |

## S4 Anna search 'water bottle'

| product | shown p | bought/shown (same condition) | overall rate (n) |
|---|---|---|---|
| PetNord Water Bottle, small | 21 % | 2/6 = 0.33 | 0.111 (36) |
| PetNord Water Bottle, medium | 10 % | 1/11 = 0.09 | 0.097 (31) |
| PetNord Water Conditioner | 10 % | 0/0 | 0.088 (34) |
| PetNord Water Fountain | 7 % | 0/0 | 0.038 (78) |
| Tetra Water Conditioner, twin pack | 7 % | 0/1 = 0.00 | 0.111 (45) |
| Trixie Water Bottle, medium | 6 % | 1/11 = 0.09 | 0.051 (39) |
| Trixie Water Fountain | 5 % | 0/2 = 0.00 | 0.055 (91) |
| JBL Water Conditioner | 3 % | 0/1 = 0.00 | 0.027 (37) |
| Tetra Water Conditioner, single | 2 % | 0/1 = 0.00 | 0.026 (39) |
| Trixie Water Bottle, small | 2 % | 0/12 = 0.00 | 0.023 (43) |

## S5 drawer alternatives of Trixie Hideout, small

| product | shown p | bought/shown (same condition) | overall rate (n) |
|---|---|---|---|
| Trixie Hideout, medium | 46 % | 5/11 = 0.46 | 0.286 (42) |
| PetNord Hideout | 37 % | 2/5 = 0.40 | 0.238 (21) |
