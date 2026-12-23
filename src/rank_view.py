import glob, pathlib
import pandas as pd
import gtfs_kit as gk

ROOT = pathlib.Path(__file__).resolve().parent.parent
r = pd.read_csv(ROOT / "docs" / "route_ranking.csv")
r = r[(r.gaps >= 15) & (r.checkpoints >= 4)].copy()

feed = gk.read_feed(glob.glob(str(ROOT / "data" / "raw" / "*.zip"))[0], dist_units="km")
st = feed.stop_times.merge(feed.trips[["trip_id", "route_id"]], on="trip_id")
stops = st.groupby(["route_id", "trip_id"]).size().groupby("route_id").median()
names = feed.routes.set_index("route_id").route_desc

r["route"] = r.route.astype(str)
r["stops"] = r.route.map(stops)
r["name"] = r.route.map(names)
print(r.sort_values("cv", ascending=False).to_string(index=False))