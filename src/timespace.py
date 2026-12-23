import glob, pathlib, sqlite3
import numpy as np
import pandas as pd
import gtfs_kit as gk
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from geo import to_xy, along

ROOT = pathlib.Path(__file__).resolve().parent.parent
ROUTES = ["2203", "2452"]

feed = gk.read_feed(glob.glob(str(ROOT / "data" / "raw" / "*.zip"))[0], dist_units="km")
con = sqlite3.connect(ROOT / "data" / "buses.db")
pos = pd.read_sql("SELECT * FROM positions", con)
pos = pos[pos.lat.between(28.40, 28.90) & pos.lon.between(76.80, 77.40)]
(ROOT / "docs").mkdir(exist_ok=True)

for r in ROUTES:
    trips = feed.trips[feed.trips.route_id.astype(str) == r]
    sid = trips.shape_id.value_counts().index[0]
    sh = feed.shapes[feed.shapes.shape_id == sid].sort_values("shape_pt_sequence")
    P = to_xy(sh.shape_pt_lat, sh.shape_pt_lon)

    d = pos[pos.route_id.astype(str) == r].sort_values(["vehicle_id", "ts"]).copy()
    res = [along(P, q) for q in to_xy(d.lat.values, d.lon.values)]
    d["km"] = [x[0] / 1000 for x in res]
    d["off"] = [x[1] for x in res]
    total = res[0][2] / 1000
    d = d[d.off <= 150]
    d["t"] = pd.to_datetime(d.ts, unit="s", utc=True).dt.tz_convert("Asia/Kolkata")
    svc = d[(d.km > 0.5) & (d.km < total - 0.5)]
    print(f"\nRoute {r}: length {total:.1f} km, readings on shape {len(d)}, "
          f"in service {len(svc)}, buses {svc.vehicle_id.nunique()}")

    plt.figure(figsize=(10, 5))
    for vid, g in svc.groupby("vehicle_id"):
        plt.plot(g.t, g.km, marker=".", lw=1)
    plt.xlabel("Time"); plt.ylabel("Distance along route (km)")
    plt.title(f"Route {r}: bus positions over time")
    plt.gcf().autofmt_xdate()
    out = ROOT / "docs" / f"timespace_{r}.png"
    plt.tight_layout(); plt.savefig(out, dpi=150); plt.close()
    print("Saved", out)

    for cp in np.arange(5, total, 5):
        times = []
        for vid, g in svc.groupby("vehicle_id"):
            g = g.sort_values("ts")
            k, ts = g.km.values, g.ts.values
            for i in range(1, len(g)):
                if k[i - 1] < cp <= k[i] and ts[i] - ts[i - 1] < 300:
                    f = (cp - k[i - 1]) / (k[i] - k[i - 1])
                    times.append(ts[i - 1] + f * (ts[i] - ts[i - 1]))
        times = sorted(times)
        gaps = [round(x / 60, 1) for x in np.diff(times)]
        print(f"  Checkpoint {cp:.0f} km: {len(times)} buses crossed; gaps (min): {gaps}")