import glob, pathlib, sqlite3
import numpy as np
import pandas as pd
import gtfs_kit as gk
from geo import to_xy, along
from sim_ctrl import BASE_RATE, km, WARMUP
from env2 import BusEnv2, no_op

ROOT = pathlib.Path(__file__).resolve().parent.parent
ROUTE = "3476"
con = sqlite3.connect(ROOT / "data" / "buses.db")

# --- coverage: how much data exists in each hour of the day (all routes) ---
c = pd.read_sql("SELECT ts/3600 AS h, COUNT(*) AS n FROM positions GROUP BY h", con)
c["t"] = pd.to_datetime(c.h * 3600, unit="s", utc=True).dt.tz_convert("Asia/Kolkata")
cov = c.groupby(c.t.dt.hour).n.sum()
print("Readings by hour of day (IST):")
print(cov.to_string())

# --- observed gaps on route 3476 ---
feed = gk.read_feed(glob.glob(str(ROOT / "data" / "raw" / "*.zip"))[0], dist_units="km")
trips = feed.trips[feed.trips.route_id.astype(str) == ROUTE]
sid = trips.shape_id.value_counts().index[0]
sh = feed.shapes[feed.shapes.shape_id == sid].sort_values("shape_pt_sequence")
P = to_xy(sh.shape_pt_lat, sh.shape_pt_lon)

pos = pd.read_sql("SELECT * FROM positions WHERE route_id = ?", con, params=[ROUTE])
pos = pos.sort_values(["vehicle_id", "ts"]).copy()
res = [along(P, q) for q in to_xy(pos.lat.values, pos.lon.values)]
pos["km"] = [x[0] / 1000 for x in res]
pos["off"] = [x[1] for x in res]
total = res[0][2] / 1000
pos = pos[(pos.off <= 150) & (pos.km > 0.5) & (pos.km < total - 0.5)]
moved = pos.groupby("vehicle_id").km.agg(lambda s: s.max() - s.min())
pos = pos[pos.vehicle_id.isin(moved[moved > 0.5].index)]
print("\nRoute", ROUTE, "readings in service:", len(pos), " buses:", pos.vehicle_id.nunique())

rows = []
for cp in np.arange(2, total - 1, 2):
    times = []
    for vid, g in pos.groupby("vehicle_id"):
        k, ts = g.km.values, g.ts.values
        for i in range(1, len(g)):
            if k[i - 1] < cp <= k[i] and ts[i] - ts[i - 1] <= 180 and k[i] - k[i - 1] < 3:
                f = (cp - k[i - 1]) / (k[i] - k[i - 1])
                times.append(ts[i - 1] + f * (ts[i] - ts[i - 1]))
    times = np.sort(times)
    for a, b in zip(times[:-1], times[1:]):
        if 10 <= b - a <= 1200:
            rows.append(dict(cp=cp, ts=b, gap=(b - a) / 60))
obs = pd.DataFrame(rows)
if obs.empty:
    raise SystemExit("No gaps measured yet. Collect more data.")
obs["hour"] = pd.to_datetime(obs.ts, unit="s", utc=True).dt.tz_convert("Asia/Kolkata").dt.hour
print("\nObserved gaps (min) by hour, need 15 or more gaps:")
for h, g in obs.groupby("hour"):
    if len(g) >= 15:
        m = g.gap.mean()
        print(f"  hour {h:2d}: gaps {len(g):4d}  mean {m:5.1f}  CV {g.gap.std() / m:.2f}"
              f"  share under quarter of mean {np.mean(g.gap < 0.25 * m):.2f}")
obs.to_csv(ROOT / "docs" / "observed_gaps_3476.csv", index=False)

# --- simulated gaps in the same distance bands ---
bins = [(0.5, 7), (7, 14), (14, 21)]
print("\nSimulated CV by distance band (no control, 30 runs):")
for demand in (0.4, 0.6, 1.0):
    vals = {b: [] for b in bins}
    for s in range(400, 430):
        e = BusEnv2(BASE_RATE * demand, s, no_op); e.run()
        for lo, hi in bins:
            idx = [i for i in range(1, len(km) - 1) if lo <= km[i] < hi]
            cvs = []
            for i in idx:
                g = np.diff(e.dep[WARMUP:, i]) / 60
                cvs.append(g.std() / g.mean())
            vals[(lo, hi)].append(np.mean(cvs))
    print(f"  demand {demand}: " + ", ".join(f"{lo}-{hi} km {np.mean(v):.2f}" for (lo, hi), v in vals.items()))

print("\nObserved CV by distance band, all hours together:")
for lo, hi in bins:
    g = obs[(obs.cp >= lo) & (obs.cp < hi)].gap
    if len(g) >= 15:
        print(f"  {lo}-{hi} km: gaps {len(g)}  mean {g.mean():.1f}  CV {g.std() / g.mean():.2f}")