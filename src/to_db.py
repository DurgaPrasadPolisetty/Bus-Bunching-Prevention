import pathlib, sqlite3
from google.transit import gtfs_realtime_pb2

ROOT = pathlib.Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "buses.db"
FILES = sorted((ROOT / "data" / "realtime").glob("*.pb"))

con = sqlite3.connect(DB)
con.execute("""CREATE TABLE IF NOT EXISTS positions(
    ts INTEGER, vehicle_id TEXT, trip_id TEXT, route_id TEXT,
    lat REAL, lon REAL, speed REAL,
    UNIQUE(vehicle_id, ts))""")
con.execute("CREATE TABLE IF NOT EXISTS loaded_files(name TEXT PRIMARY KEY)")

done = {r[0] for r in con.execute("SELECT name FROM loaded_files")}
new = 0
for path in FILES:
    if path.name in done:
        continue
    rt = gtfs_realtime_pb2.FeedMessage()
    try:
        rt.ParseFromString(path.read_bytes())
    except Exception as e:
        print("skip", path.name, e)
        continue
    rows = []
    for e in rt.entity:
        v = e.vehicle
        rows.append((v.timestamp, v.vehicle.id, v.trip.trip_id, v.trip.route_id,
                     v.position.latitude, v.position.longitude, v.position.speed))
    con.executemany("INSERT OR IGNORE INTO positions VALUES (?,?,?,?,?,?,?)", rows)
    con.execute("INSERT INTO loaded_files VALUES (?)", (path.name,))
    con.commit()
    new += 1

print("Files loaded now:", new, "of", len(FILES))
print("Total rows:", con.execute("SELECT COUNT(*) FROM positions").fetchone()[0])
con.close()