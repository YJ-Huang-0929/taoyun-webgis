import os, json, requests, pandas as pd
from datetime import datetime, timezone
from pathlib import Path
AUTH = "https://tdx.transportdata.tw/auth/realms/TDXConnect/protocol/openid-connect/token"
BASE = "https://tdx.transportdata.tw/api/basic"
tok = requests.post(AUTH, data={"grant_type": "client_credentials", "client_id": os.environ["TDX_CLIENT_ID"],
                                "client_secret": os.environ["TDX_CLIENT_SECRET"]}, timeout=30).json()["access_token"]
H = {"Authorization": f"Bearer {tok}"}
now = datetime.now(timezone.utc); day = now.strftime("%Y-%m-%d"); Path("data").mkdir(exist_ok=True)
def grab(path, key, name):
    j = requests.get(BASE + path, params={"$format": "JSON", "$top": 100000}, headers=H, timeout=60).json()
    rows = j.get(key, j) if isinstance(j, dict) else j
    df = pd.json_normalize(rows).assign(collected_at_utc=now.isoformat())
    f = Path(f"data/{name}_{day}.csv"); df.to_csv(f, mode="a", header=not f.exists(), index=False, encoding="utf-8")
grab("/v1/Parking/OffStreet/ParkingAvailability/City/Taoyuan", "ParkingAvailabilities", "parking")
grab("/v2/Bike/Availability/City/Taoyuan", "value", "youbike")
