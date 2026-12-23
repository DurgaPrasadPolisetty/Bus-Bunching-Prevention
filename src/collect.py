import os, time, datetime, pathlib, requests
from dotenv import load_dotenv

ROOT = pathlib.Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

KEY = os.getenv("TS_API_KEY")
URL = os.getenv("TS_URL")
FOLDER = ROOT / "data" / "realtime"
EVERY_SECONDS = 60

os.makedirs(FOLDER, exist_ok=True)
print("Saving to:", FOLDER)
print("Collecting. Press Ctrl+C to stop.")

while True:
    now = datetime.datetime.now()
    try:
        r = requests.get(URL, headers={"x-api-key": KEY}, timeout=30)
        if r.status_code == 200 and len(r.content) > 0:
            name = now.strftime("%Y%m%d_%H%M%S") + ".pb"
            with open(FOLDER / name, "wb") as f:
                f.write(r.content)
            print(now.strftime("%H:%M:%S"), "saved", name, len(r.content), "bytes")
        else:
            print(now.strftime("%H:%M:%S"), "problem, status", r.status_code)
    except Exception as e:
        print(now.strftime("%H:%M:%S"), "error:", e)
    time.sleep(EVERY_SECONDS)