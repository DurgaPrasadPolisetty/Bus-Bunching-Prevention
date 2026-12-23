import glob, pathlib, sqlite3
import numpy as np
import pandas as pd
import gtfs_kit as gk
from geo import to_xy, along

ROOT = pathlib.Path(__file__).resolve().parent.parent
ROUTE = "3476"

feed = gk.read_feed(glob.glob(str(ROOT / "data" / "raw" / "*.zip"))[0], dist_units="km")
trips = feed.trips[feed.trips.route_id.astype(str) == ROUTE]
sids = sorted(trips.service_id.unique())

print("Service IDs on this route:", sids)
print(trips.groupby("service_id").size().to_string())
if feed.calendar is not None:
    print("\nCalendar:")
    print(feed.calendar[feed.calendar.service_id.isin(sids)].to_string(index=False))
else:
    print("\nNo calendar.txt in this feed")
if feed.calendar_dates is not None:
    print("\nCalendar exceptions (first 10):")
    print(feed.calendar_dates[feed.calendar_dates.service_id.isin(sids)].head(10).to_string(index=False))

def secs(t):
    h, m, s = map(int, str(t).split(":"))
    return h * 3600 + m * 60 + s

st = feed.stop_times[feed.stop_times.trip_id.isin(trips.trip_id)].dropna(
    subset=["arrival_time", "departure_time"]).copy()
st["arr"] = st.arrival_time.map(secs)
st["dep"] = st.departure_time.map(secs)
g = st.groupby("trip_id").agg(n=("stop_id", "size"), start=("dep", "min"), end=("arr", "max"))
full = g[g.n == g.n.max()].copy()
full["run_min"] = (full.end - full.start) / 60
full["hour"] = full.start // 3600
print("\nFull trips:", len(full), "of", len(g))
print("Scheduled run time (minutes):")
print(full.run_min.describe().to_string())
print("\nMedian scheduled run time by start hour:")
print(full.groupby("hour").run_min.median().round(0).to_string())
print("Scheduled average speed (km/h):", round(20.8 / (full.run_min.median() / 60), 1))

# Live speeds
con = sqlite3.connect(ROOT / "data" / "buses.db")
pos = pd.read_sql("SELECT * FROM positions WHERE route_id = ?", con, params=[ROUTE])
sid = trips.shape_id.value_counts().index[0]
sh = feed.shapes[feed.shapes.shape_id == sid].sort_values("shape_pt_sequence")
P = to_xy(sh.shape_pt_lat, sh.shape_pt_lon)
pos = pos.sort_values(["vehicle_id", "ts"]).copy()
res = [along(P, q) for q in to_xy(pos.lat.values, pos.lon.values)]
pos["km"] = [x[0] / 1000 for x in res]
pos["off"] = [x[1] for x in res]
total = res[0][2] / 1000
pos = pos[(pos.off <= 150) & (pos.km > 0.5) & (pos.km < total - 0.5)]
pos["dkm"] = pos.groupby("vehicle_id").km.diff()
pos["dt"] = pos.groupby("vehicle_id").ts.diff()
ok = pos[(pos.dt > 0) & (pos.dt <= 180) & (pos.dkm >= 0)]
ok = ok.assign(kmh=ok.dkm / (ok.dt / 3600))
print("\nLive buses on route:", pos.vehicle_id.nunique(), " speed samples:", len(ok))
print("Live speed (km/h):")
print(ok.kmh.describe().round(1).to_string())
print("Share of samples below 2 km/h (stopped):", round((ok.kmh < 2).mean(), 2))
print("Average speed while moving (km/h):", round(ok[ok.kmh >= 2].kmh.mean(), 1))