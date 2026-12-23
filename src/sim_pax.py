import pathlib
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = pathlib.Path(__file__).resolve().parent.parent
stops = pd.read_csv(ROOT / "docs" / "route_3476_stops.csv")
km = stops.km.values
names = stops.stop_name.values
n = len(km)

SPEED, SIGMA, HEADWAY = 22, 0.25, 300
N_BUSES, WARMUP, MIN_GAP = 24, 3, 10
FIXED_DWELL = 20                      # used when passengers are switched off
BASE_DWELL, BOARD_S, ALIGHT_S = 5, 2.5, 1.5
ALIGHT_FRAC, CAPACITY = 0.15, 70
BASE_RATE = np.full(n, 1.0)           # passengers per minute at each stop
BASE_RATE[0] = 3.0
for i, nm in enumerate(names):
    if "Metro" in nm and i > 0:
        BASE_RATE[i] = 2.0
BASE_RATE[-1] = 0.0
RATE = BASE_RATE.copy()


def simulate(seed, pax=True):
    rng = np.random.default_rng(seed)
    dep = np.zeros((N_BUSES, n)); arr = np.zeros((N_BUSES, n))
    queue = np.zeros(n)
    waitsum = boarded = left = 0.0
    maxload = 0
    for b in range(N_BUSES):
        onboard = 0
        for i in range(n):
            if i == 0:
                arr[b, 0] = dep[b, 0] = b * HEADWAY
                if pax:
                    waiting = queue[0] + rng.poisson(RATE[0] * HEADWAY / 60)
                    board = min(waiting, CAPACITY)
                    queue[0] = waiting - board
                    onboard = board
                continue
            base = (km[i] - km[i - 1]) / SPEED * 3600
            arr[b, i] = dep[b, i - 1] + base * rng.lognormal(-SIGMA ** 2 / 2, SIGMA)
            if b > 0:
                arr[b, i] = max(arr[b, i], dep[b - 1, i] + MIN_GAP)
            if not pax:
                dep[b, i] = arr[b, i] + FIXED_DWELL
                continue
            prev = dep[b - 1, i] if b > 0 else arr[b, i] - HEADWAY
            gap = arr[b, i] - prev
            waiting = queue[i] + rng.poisson(RATE[i] * gap / 60)
            alight = onboard if i == n - 1 else rng.binomial(onboard, ALIGHT_FRAC)
            onboard -= alight
            board = min(waiting, CAPACITY - onboard)
            queue[i] = waiting - board
            onboard += board
            dep[b, i] = arr[b, i] + BASE_DWELL + BOARD_S * board + ALIGHT_S * alight
            if b >= WARMUP:
                waitsum += board * gap / 2
                boarded += board
                left += queue[i]
                maxload = max(maxload, onboard)
    return dep, arr, (waitsum / max(boarded, 1) / 60, left / (N_BUSES - WARMUP), maxload)


CHECK = [5, 15, 25, 35]
print("Scenario        | run time | gap CV at 2, 7, 13, 20 km | wait | left/bus | max load")
for label, scale, pax in [("No passengers", 0, False), ("Low demand x0.4", 0.4, True),
                          ("Medium x0.6", 0.6, True), ("High x1.0", 1.0, True)]:
    RATE = BASE_RATE * scale
    cv = {i: [] for i in CHECK}
    run, wait, left, load = [], [], [], []
    for s in range(20):
        dep, arr, (w, l, m) = simulate(s, pax)
        run.append(((arr[WARMUP:, -1] - dep[WARMUP:, 0]) / 60).mean())
        for i in CHECK:
            g = np.diff(dep[WARMUP:, i]) / 60
            cv[i].append(g.std() / g.mean())
        wait.append(w); left.append(l); load.append(m)
    cvs = [round(float(np.mean(cv[i])), 2) for i in CHECK]
    print(f"{label:15s} | {np.mean(run):6.1f}   | {cvs} | {np.mean(wait):.1f} | {np.mean(left):.1f} | {max(load)}")

RATE = BASE_RATE * 0.6

dep, arr, _ = simulate(1, True)
plt.figure(figsize=(10, 5))
for b in range(N_BUSES):
    plt.plot(dep[b] / 60, km, lw=1)
plt.xlabel("Time (min)"); plt.ylabel("Distance along route (km)")
plt.title("Simulated route 3476 with passengers, no control")
plt.tight_layout(); plt.savefig(ROOT / "docs" / "sim_pax.png", dpi=150)
print("\nSaved docs/sim_pax.png")