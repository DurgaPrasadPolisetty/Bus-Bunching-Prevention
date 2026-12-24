## What each bus sees (state)

| # | Feature | Source |
|---|---|---|
| 1 | Forward gap (time since the bus ahead left this stop) ÷ planned gap | Live positions |
| 2 | Backward gap (estimated time until the bus behind arrives) ÷ planned gap | Live positions |
| 3 | Schedule deviation (seconds, scaled) | Static timetable |
| 4 | Estimated onboard load ÷ capacity | **Estimated** |
| 5 | Estimated people waiting at this stop and the next stop | **Estimated** from gap since the last bus and an arrival rate |
| 6 | Stop number ÷ number of stops, plus flags: control stop, interchange stop | Static data |
| 7 | Skips used so far on this trip | Internal |

Features 4 and 5 are estimates because Delhi publishes no passenger counts. State that on the slide.

## What each bus chooses (actions)

| Action | Options |
|---|---|
| Hold at this stop | 0, 15, 30, 60, 90 or 120 seconds |
| Skip the next stop | no or yes |
| Speed advice for the next segment | −10%, 0 or +10% |

## Safety rules (an action mask)

The agent can only pick allowed actions:

1. Never skip the first, last or an interchange (Metro) stop.
2. Never skip a stop with more than 15 people estimated waiting.
3. Never skip two stops in a row, and at most 3 skips per trip.
4. Skip only if the bus behind is estimated to arrive within 5 minutes, so skipped passengers are served.
5. Hold at most 120 seconds per stop, and at most 6 minutes per trip.
6. Speed advice never takes speed above 40 km/h or below 15 km/h.

## What it is rewarded for

For each decision, the reward is the negative of a sum of penalties:

- **Uneven gaps:** the squared deviation of the forward and backward gaps from the target gap.
- **Holding cost:** people on board × seconds held.
- **Left behind:** people who couldn't board.
- **Skipped passengers:** people waiting at a skipped stop × the wait until the next bus.

Weights between these terms are tuned, then fixed before the final comparison. If the weights are tuned on the same runs used for reporting, the results are biased, so we keep separate runs for tuning and for reporting.

## How MAPPO fits

- One shared policy network is used by all buses (parameter sharing), with each bus's own state as input.
- The central critic, used only in training, sees the states of all buses on the route, ordered by position along it.
- At run time only the policy is used, and it needs only the bus's own observations.

