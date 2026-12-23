import pathlib
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = pathlib.Path(__file__).resolve().parent.parent
stops = pd.read_csv(ROOT / "docs" / "route_3476_stops.csv")
km = stops.km.values
n = len(km)

SPEED = 22        # km/h while moving
DWELL = 20        # seconds at each stop
SIGMA = 0.25      # random variation in travel time
HEADWAY = 5 * 60  # scheduled gap between departures (s)
N_BUSES = 12
MIN_GAP = 10      # seconds a bus must stay behind its leader
rng = np.random.default_rng(1)

dep = np.zeros((N_BUSES, n))
arr = np.zeros((N_BUSES, n))
for b in range(N_BUSES):
    dep[b, 0] = b * HEADWAY
    for i in range(1, n):
        base = (km[i] - km[i - 1]) / SPEED * 3600
        noise = rng.lognormal(-SIGMA ** 2 / 2, SIGMA)
        arr[b, i] = dep[b, i - 1] + base * noise
        if b > 0:
            arr[b, i] = max(arr[b, i], dep[b - 1, i] + MIN_GAP)
        dep[b, i] = arr[b, i] + DWELL

run = (arr[:, -1] - dep[:, 0]) / 60
print("Simulated run time (min): mean %.1f, std %.1f  (schedule: 67.9)" % (run.mean(), run.std()))

for i in [5, 15, 25, 35]:
    gaps = np.diff(dep[:, i]) / 60
    print("Stop %2d (%5.1f km): mean gap %.1f min, CV %.2f"
          % (i, km[i], gaps.mean(), gaps.std() / gaps.mean()))

fig, ax = plt.subplots(figsize=(10, 5))
for b in range(N_BUSES):
    ax.plot(dep[b] / 60, km, lw=1)
ax.set_xlabel("Time (min)"); ax.set_ylabel("Distance along route (km)")
ax.set_title("Simulated route 3476: no control, no passengers")
fig.tight_layout()
fig.savefig(ROOT / "docs" / "sim_nocontrol.png", dpi=150)
print("Saved docs/sim_nocontrol.png")