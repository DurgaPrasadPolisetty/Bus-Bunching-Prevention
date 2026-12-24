## 0. Overview

Pipeline: live and static feeds → cleaning and database → placing buses along the route → gap measurement and hotspot ranking → event-driven simulator with estimated demand → baseline and rule-based controllers → agent design (MAPPO, designed only).

| Part | Status |
|---|---|
| Data pipeline, hotspot ranking | Implemented (final ranking awaits more data) |
| Simulator, demand model, baselines, evaluation | Implemented |
| Hand-written multi-action rule | Implemented |
| Reward and MAPPO training | **Designed only, not trained** |

## 1. Data pipeline

**Inputs.** Static GTFS (agency DIMTS): stops, routes, trips, stop times, route shapes. Real-time GTFS: vehicle ID, route ID, trip ID, latitude, longitude, speed and timestamp, saved every 60 seconds. Not available: passenger counts, and live trip IDs that match static trips.

**Storage and cleaning.**
1. Each snapshot is kept unchanged as a `.pb` file.
2. Readings go into SQLite, with a repeated (bus, timestamp) pair stored once.
3. Only readings inside a Delhi rectangle (latitude 28.40 to 28.90, longitude 76.80 to 77.40) are used. This is a rough filter, not the city boundary.
4. Readings with latitude or longitude of zero are removed (none were found so far).

**Linking to routes.** Buses are linked by `route_id` (about 93% of live route IDs exist in the static routes). Trips are not used, because live trips are marked as added and none matched. Each route ID is one direction. The most common `shape_id` of its trips is the route path.

**Placing a bus on its route.**
1. Convert to metres: x = longitude × 111,320 × cos(28.6°), y = latitude × 110,540.
2. Project the point onto the route polyline. Position = length up to the nearest segment plus the fraction along it (km).
3. Keep a reading only if it is within 150 m of the shape.
4. Drop readings within 0.5 km of either end (terminals).
5. Drop buses that moved less than 0.5 km during the whole period (parked).

**Measuring gaps.** Checkpoints every 2 km. For consecutive readings of one bus less than 300 s apart that straddle a checkpoint, the crossing time is linearly interpolated. Sorted crossing times at one checkpoint give gaps (headways). A checkpoint needs at least 4 crossings.

**Limits.** Readings come about once a minute, so crossing times carry roughly 20 to 30 s of error. `rank_routes.py` has no cap on gap size, so over several days the overnight break between the last and first bus would count as a headway. **Cap gaps (for example 10 s to 20 min, as `validate.py` does) before the final ranking.**

## 2. Hotspot ranking

Candidates are routes with at least 6 live buses. At each valid checkpoint:
- CV = standard deviation of gaps ÷ mean gap.
- Bunched share = fraction of gaps below 0.25 × the mean gap.

A route's score is the average over its checkpoints, ranked by CV. The ranking view shows only routes with at least 15 gaps and 4 checkpoints. Not yet included: dwell time, per-stop ranking, and separation of peak from off-peak.

**Choice of working route.** Route 3476 (Uttam Nagar Terminal to Ghuman Hera Depot 2) was chosen provisionally: it ranked high in two early runs, has 36 stops over 20.8 km, at least 9 buses in service, and all stops within 15 m of its shape. The final choice repeats the ranking on the full dataset.

## 3. Simulator (Implemented)

**Structure.** An event-driven simulation of 24 buses on one route, with a priority queue ordered by time. The first 3 buses are warm-up and excluded from metrics. Rules:
- A bus can't be processed at a stop until the bus ahead has been processed there.
- A bus cannot arrive at a stop before the leader has left it plus 10 s.
- So buses never overtake (checked: 0 order violations).

**Movement.** Travel time between stops = distance ÷ (22 km/h × speed factor) × a random factor from a lognormal distribution with mean 1 and σ = 0.25. 22 km/h was chosen so the simulated trip time (about 67 to 69 min with passengers at demand 0.6) matches the timetable's 67.9 min. The measured live average was about 23 km/h on one afternoon.

**Dispatch.** Scheduled departure every 300 s. Optional jitter: departure times are perturbed by Normal(0, σ_j), sorted, with a 10 s minimum gap. σ_j = 0 and 120 s are used as bracketing cases.

**Dwell.** At each non-terminal stop: 5 s + 2.5 s per boarding passenger + 1.5 s per alighting passenger, plus any hold.

## 4. Demand model (assumed, not measured)

- **Arrivals:** Poisson, with mean = rate × time since the previous bus left that stop. Rates per stop: 1 per minute; 3 at the first stop; 2 at Metro-station stops; 0 at the last stop. Scaled by demand factors 0.4, 0.6 (main) and 1.0.
- **Alighting:** each passenger on board alights with probability 0.15 at each stop; everyone alights at the last stop.
- **Boarding:** min(waiting, capacity 70 − on board). The rest stay in the queue for the next bus.
- **Main demand 0.6** was chosen because its trip time is closest to the schedule and almost nobody is left behind. It is not a measurement of Delhi demand.

## 5. Metrics

- **cv:** mean over stops (from the fourth stop on) of the standard deviation ÷ mean of consecutive departure gaps. Lower is more even.
- **bunched:** share of gaps under 0.25 × the 300 s planned gap.
- **wait:** mean passenger wait in minutes. A passenger left behind counts a full gap, and a new arrival counts half a gap on average.
- **left:** passengers left behind per bus.
- **hold:** average minutes a boarded passenger spends on a bus held at a stop.
- **run:** trip time in minutes. **skips** and **skipped_pax:** skips per trip and passengers waiting at skipped stops.

## 6. Baselines and the hand-written rule (Implemented)

**Control stops:** every fifth stop (5, 10, 15, 20, 25, 30). **Hold options:** 0, 15, 30, 60, 90, 120 s, maximum 360 s per trip.

- **No control.**
- **Schedule-based** (older script only): hold until the scheduled departure, up to 120 s.
- **Headway-based (tuned):** at control stops, hold for (target − forward gap ÷ 300 s) × 300 s, rounded down to an allowed option. The target was tuned on seeds 0 to 29. **Best target = 1.0** at every jitter level tested.
- **Multi-action rule:**
  - Hold: same rule as headway-based but with target **0.9**. This was not retuned, so it is slightly different from the tuned baseline.
  - Skip: if allowed by the safety rules and forward gap > 1.0 and estimated backward gap < 0.5.
  - Speed: 0.9× if forward gap < 0.7; 1.1× if backward gap < 0.6; otherwise 1.0.
  - Thresholds were fixed in advance and not tuned.

## 7. Agent design (Designed; interface implemented, not trained)

**Observation (10 values):** forward gap ÷ 300 s; estimated backward gap ÷ 300 s; schedule deviation ÷ 300 s; load ÷ 70; people waiting here ÷ 30; estimated people waiting at the next stop ÷ 30; position ÷ number of stops; control-stop flag; Metro-stop flag; skips used ÷ 3. The backward gap is estimated by extrapolating the following bus from its last departure. Waiting counts are estimates.

**Actions (one decision per stop served):** hold (6 options), skip the next stop (2), speed factor on the next segment (3).

**Safety rules (action mask).** Skipping is allowed only if:
- the next stop is neither the terminal nor a Metro stop,
- fewer than 3 skips have been used on the trip,
- estimated waiting at that stop is at most 15 people,
- the bus behind is estimated to arrive within 5 minutes,
- the bus ahead has already passed that stop.

Because the decision is taken only at stops a bus serves, it can't skip two in a row. Holding is allowed only if the trip total stays within 360 s.

**Reward (Designed only, not coded).** For each decision:

r = − [ w1·((g_f − 1)² + (g_b − 1)²) + w2·(onboard × hold seconds ÷ 3600) + w3·N_left + w4·N_skip·W ]

where g_f and g_b are the normalised forward and backward gaps, N_left is the number of people left behind at this stop, N_skip is the number of people waiting at a skipped stop and W is their expected wait until the next bus. The weights are to be tuned on tuning seeds and fixed before the final comparison.

## 8. MAPPO (Designed only)

- **Actor:** one shared network for all buses, taking the bus's own observation, with three categorical outputs (hold, skip, speed). Forbidden actions have their logits set to minus infinity. The joint log-probability is the sum of the three.
- **Central critic:** used only in training. Input = the features of all buses currently on the route, ordered by position along it (position, load, forward gap, schedule deviation), padded to a fixed size.
- **Update:** PPO clipped objective, with r = π_new ÷ π_old,
  L = E[min(r·A, clip(r, 1 − ε, 1 + ε)·A)],
  advantages A by generalised advantage estimation from the critic. The critic is trained by mean-squared error on the returns, with an entropy bonus for exploration.
- **Execution:** the critic is dropped, and each bus uses only its own observation.
- **Hyperparameters:** not set. Typical starting values (discount 0.99, GAE 0.95, clip 0.2) are only starting points.
- **Asynchronous decisions:** each bus decides at each stop it serves, so trajectories are per bus, sharing a global critic.

## 9. Evaluation protocol

- Tuning seeds 0 to 29. Test seeds are fresh each time: 300 to 329, then 500 to 529. Earlier seed blocks that were looked at are not reused.
- 30 runs per setting, reporting the mean ± 95% interval (1.96 × standard deviation ÷ √30).
- Settings: demand 0.6 and 1.0, jitter 0 and 120 s.
- Only the baseline's target gap was tuned.

**Main findings (simulated, route 3476):** holding evens gaps in every setting. The multi-action rule beats tuned headway holding clearly when departures are irregular, and only slightly when they are even. Speed advice contributes most. Skipping is mixed.

## 10. Assumptions and limitations

| Item | Source |
|---|---|
| Stop positions, route shape, schedule | From GTFS |
| Speed 22 km/h | Chosen to match the schedule (live average about 23 km/h) |
| Arrival rates, boarding and alighting times, alighting fraction, capacity | **Assumed**, tested at 3 demand levels |
| Travel-time noise σ = 0.25 | **Assumed** |
| Passenger counts | Not measured, so waiting and load are estimates |
| Departure irregularity | Not calibrated, so shown at two levels |

- **Validation was weak.** The simulator's gap unevenness matches the observed average level but not its profile along the route (observed 0.80, 0.74, 0.82; simulated 0.37, 0.74, 0.99), from one day of data.
- Drivers are assumed to follow speed advice perfectly at no cost.
- One route only. No agent has been trained.