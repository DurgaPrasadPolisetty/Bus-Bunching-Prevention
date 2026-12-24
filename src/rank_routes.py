import glob, pathlib, sqlite3
import numpy as np
import pandas as pd
import gtfs_kit as gk
from geo import to_xy, along

ROOT = pathlib.Path(__file__).resolve().parent.parent
MIN_BUSES = 6        # routes with at least this many live buses
STEP_KM = 2          # checkpoint spacing
MIN_CROSS = 4        # buses needed to measure gaps at a checkpoint

feed = gk.read_feed(glob.glob(str(ROOT / "data" / "raw" / "*.zip"))[0], dist_units="km")
con = sqlite3.connect(ROOT / "data" / "buses.db")
pos = pd.read_sql("SELECT * FROM positions", con)
pos = pos[pos.lat.between(28.40, 28.90) & pos.lon.between(76.80, 77.40)]
latest = pos.sort_values("ts").groupby("vehicle_id").tail(1)
counts = latest.groupby("route_id").vehicle_id.nunique()
routes = [str(r) for r in counts[counts >= MIN_BUSES].index]
print("Routes checked:", len(routes))

def measure(r):
    trips = feed.trips[feed.trips.route_id.astype(str) == r]
    if trips.empty:
        return None
    sid = trips.shape_id.value_counts().index[0]
    sh = feed.shapes[feed.shapes.shape_id == sid].sort_values("shape_pt_sequence")
    if len(sh) < 2:
        return None
    P = to_xy(sh.shape_pt_lat, sh.shape_pt_lon)
    total = np.hypot(*np.diff(P, axis=0).T).sum() / 1000

    d = pos[pos.route_id.astype(str) == r].sort_values(["vehicle_id", "ts"]).copy()
    if d.empty:
        return None
    res = [along(P, q) for q in to_xy(d.lat.values, d.lon.values)]
    d["km"] = [x[0] / 1000 for x in res]
    d["off"] = [x[1] for x in res]
    d = d[(d.off <= 150) & (d.km > 0.5) & (d.km < total - 0.5)]
    moved = d.groupby("vehicle_id").km.agg(lambda s: s.max() - s.min())
    d = d[d.vehicle_id.isin(moved[moved > 0.5].index)]
    if d.empty:
        return None

    cvs, bunched, ngaps = [], [], 0
    for cp in np.arange(STEP_KM, total, STEP_KM):
        times = []
        for vid, g in d.groupby("vehicle_id"):
            g = g.sort_values("ts")
            k, ts = g.km.values, g.ts.values
            for i in range(1, len(g)):
                if k[i - 1] < cp <= k[i] and ts[i] - ts[i - 1] < 300:
                    f = (cp - k[i - 1]) / (k[i] - k[i - 1])
                    times.append(ts[i - 1] + f * (ts[i] - ts[i - 1]))
        if len(times) < MIN_CROSS:
            continue
        gaps = np.diff(sorted(times)) / 60
        gaps = gaps[(gaps >= 10 / 60) & (gaps <= 20)]
        if len(gaps) < MIN_CROSS - 1:
            continue
        cvs.append(gaps.std() / gaps.mean())
        bunched.append((gaps < 0.25 * gaps.mean()).mean())
        ngaps += len(gaps)
    if not cvs:
        return None
    return dict(route=r, length_km=round(total, 1), moving_buses=d.vehicle_id.nunique(),
                checkpoints=len(cvs), gaps=ngaps,
                cv=round(float(np.mean(cvs)), 2), bunched_share=round(float(np.mean(bunched)), 2))

rows = [m for m in (measure(r) for r in routes) if m]
out = pd.DataFrame(rows).sort_values("cv", ascending=False)
(ROOT / "docs").mkdir(exist_ok=True)
out.to_csv(ROOT / "docs" / "route_ranking.csv", index=False)
print("Routes with measurable gaps:", len(out))
print(out.head(15).to_string(index=False))