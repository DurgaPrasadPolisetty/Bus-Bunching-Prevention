import glob, pathlib, sqlite3
import pandas as pd
import gtfs_kit as gk

ROOT = pathlib.Path(__file__).resolve().parent.parent
feed = gk.read_feed(glob.glob(str(ROOT / "data" / "raw" / "*.zip"))[0], dist_units="km")

print("Trips columns:", list(feed.trips.columns))
print("Stop_times columns:", list(feed.stop_times.columns))
print("Has shapes:", feed.shapes is not None and len(feed.shapes) > 0)
print("Has frequencies:", feed.frequencies is not None and len(feed.frequencies) > 0)

print("\nStatic trip ID examples:")
print(feed.trips[["route_id", "trip_id"]].head(5).to_string())

# Live data: top routes by buses
con = sqlite3.connect(ROOT / "data" / "buses.db")
df = pd.read_sql("SELECT * FROM positions", con)
df = df[df.lat.between(28.40, 28.90) & df.lon.between(76.80, 77.40)]
latest = df.sort_values("ts").groupby("vehicle_id").tail(1)
top = latest.groupby("route_id").vehicle_id.nunique().sort_values(ascending=False).head(10)

st = feed.stop_times.merge(feed.trips[["trip_id", "route_id"]], on="trip_id")
stops_per_route = st.groupby("route_id").stop_id.nunique()
trips_per_route = feed.trips.groupby("route_id").size()
names = feed.routes.set_index("route_id").route_desc

print("\nTop 10 routes by live buses:")
for r, n in top.items():
    r = str(r)
    print(r, "| live buses:", n,
          "| stops:", stops_per_route.get(r, "n/a"),
          "| scheduled trips:", trips_per_route.get(r, "n/a"),
          "|", names.get(r, "not in static"))