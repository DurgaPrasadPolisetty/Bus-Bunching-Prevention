import glob, pathlib
import numpy as np
import pandas as pd
import gtfs_kit as gk
from geo import to_xy, along

ROOT = pathlib.Path(__file__).resolve().parent.parent
ROUTE = "3476"

feed = gk.read_feed(glob.glob(str(ROOT / "data" / "raw" / "*.zip"))[0], dist_units="km")
trips = feed.trips[feed.trips.route_id.astype(str) == ROUTE]
print("Variants (shape, direction, service):")
print(trips.groupby(["shape_id", "direction_id", "service_id"]).size())

sid = trips.shape_id.value_counts().index[0]
main = trips[trips.shape_id == sid]
service = main.service_id.value_counts().index[0]
main = main[main.service_id == service]
print("\nUsing shape", sid, " service", service, " trips", len(main))

sh = feed.shapes[feed.shapes.shape_id == sid].sort_values("shape_pt_sequence")
P = to_xy(sh.shape_pt_lat, sh.shape_pt_lon)

st = feed.stop_times[feed.stop_times.trip_id.isin(main.trip_id)]
best = st.groupby("trip_id").size().idxmax()
one = st[st.trip_id == best].sort_values("stop_sequence")
one = one.merge(feed.stops[["stop_id", "stop_name", "stop_lat", "stop_lon"]], on="stop_id")

res = [along(P, q) for q in to_xy(one.stop_lat.values, one.stop_lon.values)]
one["km"] = [round(x[0] / 1000, 2) for x in res]
one["off_m"] = [round(x[1]) for x in res]
print("\nStops on a full trip:", len(one), " route length (km):", round(res[0][2] / 1000, 1))
print("Max distance of a stop from the route shape (m):", one.off_m.max())
print(one[["stop_sequence", "stop_name", "km", "off_m"]].to_string(index=False))
one.to_csv(ROOT / "docs" / "route_3476_stops.csv", index=False)

first = st.sort_values("stop_sequence").groupby("trip_id").head(1)
dep = first.departure_time.str.split(":", expand=True).astype(int)
first = first.assign(minute=dep[0] * 60 + dep[1]).sort_values("minute")
first["gap"] = first.minute.diff()
first["hour"] = first.minute // 60
print("\nScheduled trips per hour and median scheduled gap (minutes):")
print(first.groupby("hour").agg(trips=("trip_id", "count"), median_gap=("gap", "median")).to_string())