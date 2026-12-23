import glob, pathlib, sqlite3
import numpy as np
import pandas as pd
import gtfs_kit as gk

ROOT = pathlib.Path(__file__).resolve().parent.parent
ROUTES = ["2452", "2203", "3865", "3147"]

feed = gk.read_feed(glob.glob(str(ROOT / "data" / "raw" / "*.zip"))[0], dist_units="km")
con = sqlite3.connect(ROOT / "data" / "buses.db")
pos = pd.read_sql("SELECT * FROM positions", con)
pos = pos[pos.lat.between(28.40, 28.90) & pos.lon.between(76.80, 77.40)]
latest = pos.sort_values("ts").groupby("vehicle_id").tail(1)

def to_xy(lat, lon):
    return np.column_stack([np.asarray(lon) * 111320 * np.cos(np.radians(28.6)),
                            np.asarray(lat) * 110540])

def along(P, q):
    seg = np.diff(P, axis=0)
    seglen = np.hypot(seg[:, 0], seg[:, 1])
    cum = np.concatenate([[0], np.cumsum(seglen)])
    t = np.clip(((q - P[:-1]) * seg).sum(1) / (seglen ** 2 + 1e-9), 0, 1)
    proj = P[:-1] + t[:, None] * seg
    d = np.hypot(*(q - proj).T)
    i = d.argmin()
    return cum[i] + t[i] * seglen[i], d[i], cum[-1]

for r in ROUTES:
    trips = feed.trips[feed.trips.route_id.astype(str) == r]
    if trips.empty:
        print(r, "not in static"); continue
    shape_id = trips.shape_id.value_counts().index[0]
    sh = feed.shapes[feed.shapes.shape_id == shape_id].sort_values("shape_pt_sequence")
    P = to_xy(sh.shape_pt_lat, sh.shape_pt_lon)
    trip = trips[trips.shape_id == shape_id].trip_id.iloc[0]
    n_stops = len(feed.stop_times[feed.stop_times.trip_id == trip])
    live = latest[latest.route_id.astype(str) == r]

    rows = []
    for _, b in live.iterrows():
        s, d, total = along(P, to_xy([b.lat], [b.lon])[0])
        rows.append((s / 1000, d))
    total_km = total / 1000
    near = [x for x in rows if x[1] <= 150]
    print(f"\nRoute {r}: shapes={trips.shape_id.nunique()}, main shape {total_km:.1f} km, "
          f"stops on a trip={n_stops}")
    print(f"  Live buses: {len(live)}, within 150 m of the main shape: {len(near)}")
    print("  Positions along route (km):", sorted(round(x[0], 1) for x in near))