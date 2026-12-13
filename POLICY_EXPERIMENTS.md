# Measuring a rate change

The 50-world stress gate deliberately changes tax schedules and seeds between regimes. It detects instability. To estimate a rate contrast inside the simulator, use the same starting economy in each arm.

```sh
python3 paired_policy_v53.py --seeds 24 --warmup 16 --warmup-rate 4.5 --low 4.5 --high 16 --quarters 20 > hike.csv
python3 paired_policy_v53.py --seeds 24 --warmup 0 --low 0.5 --high 16 --quarters 20 > opening.csv
python3 paired_policy_v53.py --seeds 24 --warmup 16 --channels > channels.csv
```

The default warm-up uses the simulator's own policy announcements. A fixed warm-up and every comparison arm use a tax multiplier of 1 and a top bracket of 38%. Deep copies share the initial state and random generator positions. Different decisions can consume different draws later. The summary uses one terminal high-minus-low rent difference per seed. A zero difference is a possible outcome.

The CSV records posted rent after repricing, tenants who leased more than 0.1 units this quarter, and offered and leased units before repricing. Sum the quarterly counts for entry purchases, home foreclosures and firm defaults over the horizon. Entry is defined by prior holdings below 0.2 units. The legacy state field `foreclosures` adds both event types. Use the separate diagnostics for housing.

Borrowers face an annual mortgage-rate cutoff of 13.5% for entry and 11.5% for upgrades, including spreads. The first extra arm removes only the entry cutoff. The second substitutes the low policy component when servicing outstanding loans, retaining the high-rate bank spread and underwriting. These are sensitivity tests. Neither forces a rent response.

Farm rents now use a stable digest of the firm ID. Old trajectories depended on Python's process hash seed. Regenerate data when comparing versions.
