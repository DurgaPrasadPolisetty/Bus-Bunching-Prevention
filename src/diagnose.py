import glob, pathlib, sqlite3
import pandas as pd
import gtfs_kit as gk

ROOT = pathlib.Path(__file__).resolve().parent.parent
con = sqlite3.connect(ROOT / "data" / "buses.db")
df = pd.read_sql("SELECT * FROM positions", con)
df = df[(df.lat != 0) & (df.lon != 0)]
df = df[df.lat.between(28.40, 28.90) & df.lon.between(76.80, 77.40)]

# 1. How often does each bus report a new position?
df = df.sort_values(["vehicle_id", "ts"])
gap = df.groupby("vehicle_id").ts.diff().dropna()
print("Readings per bus (median):", df.groupby("vehicle_id").size().median())
print("Seconds between a bus's readings:")
print(gap.describe())

# 2. How many buses on a route at the same time?
latest = df.groupby("vehicle_id").tail(1)
per_route = latest.groupby("route_id").vehicle_id.nunique()
print("\nBuses per route (latest reading):")
print(per_route.describe())
print("Routes with 5 or more buses:", (per_route >= 5).sum())

# 3. Match with the static timetable (only if the file is there)
zips = glob.glob(str(ROOT / "data" / "raw" / "*.zip"))
if not zips:
    print("\nNo static file in data/raw yet. Skipping the match check.")
else:
    feed = gk.read_feed(zips[0], dist_units="km")
    print("\nStatic: stops", len(feed.stops), " routes", len(feed.routes),
          " trips", len(feed.trips), " stop_times", len(feed.stop_times))
    print(feed.routes.head(3).to_string())
    print("Live route examples:", list(latest.route_id.unique()[:5]))
    print("Live trip examples: ", list(latest.trip_id.unique()[:3]))
    lr = set(latest.route_id.astype(str))
    sr = set(feed.routes.route_id.astype(str))
    print("\nLive routes found in static routes:", len(lr & sr), "of", len(lr))
    lt = set(latest.trip_id.astype(str))
    st = set(feed.trips.trip_id.astype(str))
    print("Live trips found in static trips:  ", len(lt & st), "of", len(lt))