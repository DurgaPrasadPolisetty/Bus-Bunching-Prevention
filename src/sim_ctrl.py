import pathlib
import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent.parent
stops = pd.read_csv(ROOT / "docs" / "route_3476_stops.csv")
km = stops.km.values
names = stops.stop_name.values
n = len(km)

SPEED, SIGMA, HEADWAY = 22, 0.25, 300
N_BUSES, WARMUP, MIN_GAP = 24, 3, 10
BASE_DWELL, BOARD_S, ALIGHT_S = 5, 2.5, 1.5
ALIGHT_FRAC, CAPACITY = 0.15, 70
CONTROL = list(range(5, n - 1, 5))
MAX_HOLD, TARGET, SCHED_RUN = 120, 0.9 * HEADWAY, 67.9 * 60

BASE_RATE = np.full(n, 1.0)
BASE_RATE[0] = 3.0
for i, nm in enumerate(names):
    if "Metro" in nm and i > 0:
        BASE_RATE[i] = 2.0
BASE_RATE[-1] = 0.0


def hold_time(policy, b, i, ready, dep):
    if policy == "none" or i not in CONTROL:
        return 0.0
    if policy == "schedule":
        h = b * HEADWAY + km[i] / km[-1] * SCHED_RUN - ready
    else:
        if b == 0:
            return 0.0
        h = dep[b - 1, i] + TARGET - ready
    return float(min(max(h, 0), MAX_HOLD))


def simulate(seed, policy, rate):
    rng = np.random.default_rng(seed)
    dep = np.zeros((N_BUSES, n)); arr = np.zeros((N_BUSES, n))
    queue = np.zeros(n); last = np.zeros(n)
    waitp = boarded = holdp = left = 0.0
    maxload = 0
    for b in range(N_BUSES):
        onboard = 0
        for i in range(n):
            if i == 0:
                t = b * HEADWAY
            else:
                base = (km[i] - km[i - 1]) / SPEED * 3600
                t = dep[b, i - 1] + base * rng.lognormal(-SIGMA ** 2 / 2, SIGMA)
                if b > 0:
                    t = max(t, dep[b - 1, i] + MIN_GAP)
            arr[b, i] = t
            gap = t - (last[i] if b > 0 else t - HEADWAY)
            new = rng.poisson(rate[i] * gap / 60)
            waiting = queue[i] + new
            alight = onboard if i == n - 1 else rng.binomial(onboard, ALIGHT_FRAC)
            onboard -= alight
            board = min(waiting, CAPACITY - onboard)
            queue_after = waiting - board
            onboard += board
            ready = t + (0 if i == 0 else BASE_DWELL + BOARD_S * board + ALIGHT_S * alight)
            h = hold_time(policy, b, i, ready, dep)
            dep[b, i] = ready + h
            last[i] = dep[b, i]
            if b >= WARMUP:
                waitp += queue[i] * gap + new * gap / 2
                boarded += board
                left += queue_after
                holdp += onboard * h
                maxload = max(maxload, onboard)
            queue[i] = queue_after
    gaps = np.diff(dep[WARMUP:, 3:], axis=0)
    return dict(cv=float(np.mean(gaps.std(axis=0) / gaps.mean(axis=0))),
                bunched=float((gaps < 0.25 * HEADWAY).mean()),
                wait=waitp / max(boarded, 1) / 60,
                left=left / (N_BUSES - WARMUP),
                hold=holdp / max(boarded, 1) / 60,
                run=float((arr[WARMUP:, -1] - dep[WARMUP:, 0]).mean() / 60),
                load=maxload)


if __name__ == "__main__":
    table = []
    for demand in (0.4, 0.6, 1.0):
        rate = BASE_RATE * demand
        for pol in ("none", "schedule", "headway"):
            res = pd.DataFrame([simulate(s, pol, rate) for s in range(30)])
            table.append(dict(demand=demand, policy=pol, **res.mean().round(2).to_dict()))
    print(pd.DataFrame(table).to_string(index=False))
    out = pd.DataFrame(table)
    out.to_csv(ROOT / "docs" / "baseline_results.csv", index=False)
    print("Saved docs/baseline_results.csv")