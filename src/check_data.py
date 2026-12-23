import pathlib, sqlite3
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent.parent
con = sqlite3.connect(ROOT / "data" / "buses.db")
df = pd.read_sql("SELECT * FROM positions", con)

print("All rows:", len(df))
print("Buses:", df.vehicle_id.nunique(), " Routes:", df.route_id.nunique())
print("Zero positions:", ((df.lat == 0) | (df.lon == 0)).sum())

ok = df[(df.lat != 0) & (df.lon != 0)]
delhi = ok[ok.lat.between(28.40, 28.90) & ok.lon.between(76.80, 77.40)]
print("Inside Delhi box:", len(delhi), " Routes:", delhi.route_id.nunique(),
      " Buses:", delhi.vehicle_id.nunique())
print("Empty route IDs:", (df.route_id == "").sum())

t = pd.to_datetime(df.ts, unit="s", utc=True).dt.tz_convert("Asia/Kolkata")
print("First reading:", t.min())
print("Last reading: ", t.max())

print("\nTop 10 routes by readings (inside Delhi):")
print(delhi.route_id.value_counts().head(10))

print("\nSpeed (m/s) summary:")
print(delhi.speed.describe())