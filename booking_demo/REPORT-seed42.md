# Booking world report

- venues 64 (new: 6), proposals 9564 training and 2080 held out, extras rows 19960, answer-key requests 1074
- acceptance rate 0.209

- proposals per venue: min 0, quartile 50, median 113, max 524; new venues: [0, 1, 2, 4, 4, 5]

## Planted patterns, recovered by counting the training proposals

- event kind x venue type, accepted share: {('conference', 'business_campus'): (0.326, 368), ('conference', 'city_hotel'): (0.328, 618), ('conference', 'conference_centre'): (0.348, 587), ('conference', 'heritage_palace'): (0.034, 208), ('conference', 'resort'): (0.046, 548), ('incentive', 'business_campus'): (0.155, 446), ('incentive', 'city_hotel'): (0.324, 592), ('incentive', 'conference_centre'): (0.117, 617), ('incentive', 'heritage_palace'): (0.186, 220), ('incentive', 'resort'): (0.263, 598), ('offsite', 'business_campus'): (0.288, 423), ('offsite', 'city_hotel'): (0.254, 650), ('offsite', 'conference_centre'): (0.128, 603), ('offsite', 'heritage_palace'): (0.121, 199), ('offsite', 'resort'): (0.128, 594), ('workshop', 'business_campus'): (0.445, 366), ('workshop', 'city_hotel'): (0.238, 602), ('workshop', 'conference_centre'): (0.204, 553), ('workshop', 'heritage_palace'): (0.018, 218), ('workshop', 'resort'): (0.034, 554)}
- outdoor venues, rainy vs dry season: {'dry': (0.131, 1659), 'rainy': (0.035, 764)}; indoor: {'dry': (0.251, 4794), 'rainy': (0.233, 2347)}
- price vs budget: {'100-119%': (0.232, 1229), '80-99%': (0.308, 1552), 'over 120%': (0.071, 2651), 'under 80%': (0.253, 4132)}
- fill: {'30-59%': (0.276, 3074), '60-84%': (0.29, 1323), '85%+': (0.17, 524), '<30%': (0.146, 4643)}
- NULL, venue rating (terciles): {0: (0.229, 3888), 1: (0.161, 2374), 2: (0.218, 3302)}
- NULL, venue rating, held-out outcome minus the truth's probability (0 means rating adds nothing): {0: 0.022, 1: -0.006, 2: -0.014}; all +0.002 over 2080 proposals

## Extras (share added among accepted proposals)

- by extra: {'accommodation_block': (0.513, 1996), 'airport_transfer': (0.436, 1996), 'av_equipment': (0.301, 1996), 'breakout_rooms': (0.356, 1996), 'city_tour': (0.241, 1996), 'gala_dinner': (0.3, 1996), 'photographer': (0.152, 1996), 'team_activity': (0.388, 1996), 'welcome_drinks': (0.35, 1996), 'welcome_flowers': (0.262, 1996)}
- av_equipment by event kind and size: {('conference', '10-24'): (0.222, 27), ('conference', '100-199'): (0.584, 137), ('conference', '200+'): (0.431, 51), ('conference', '25-49'): (0.382, 123), ('conference', '50-99'): (0.52, 221), ('incentive', '10-24'): (0.304, 23), ('incentive', '100-199'): (0.258, 151), ('incentive', '200+'): (0.133, 30), ('incentive', '25-49'): (0.221, 113), ('incentive', '50-99'): (0.192, 214), ('offsite', '10-24'): (0.154, 26), ('offsite', '100-199'): (0.179, 95), ('offsite', '200+'): (0.103, 29), ('offsite', '25-49'): (0.238, 105), ('offsite', '50-99'): (0.297, 209), ('workshop', '10-24'): (0.278, 18), ('workshop', '100-199'): (0.209, 110), ('workshop', '200+'): (0.048, 21), ('workshop', '25-49'): (0.204, 103), ('workshop', '50-99'): (0.279, 190)}
- NULL, decoy welcome_flowers by event kind: {'conference': (0.254, 559), 'incentive': (0.271, 531), 'offsite': (0.248, 464), 'workshop': (0.274, 442)}
