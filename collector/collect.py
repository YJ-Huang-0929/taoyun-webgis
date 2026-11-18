"""
定時擷取 TDX 路外停車場與 YouBike 即時車位，累積成歷史資料（計畫書「歷史狀況分析」）。

由 .github/workflows/collect.yml 每 15 分鐘執行；也可在本機執行：
    export TDX_CLIENT_ID=...  TDX_CLIENT_SECRET=...
    python collector/collect.py
每天一個 CSV，附加寫入 data/snapshots/{parking,youbike}_YYYY-MM-DD.csv。
"""
import os
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

AUTH = "https://tdx.transportdata.tw/auth/realms/TDXConnect/protocol/openid-connect/token"
BASE = "https://tdx.transportdata.tw/api/basic"
OUT = Path(__file__).resolve().parents[1] / "data" / "snapshots"


def token() -> str:
    r = requests.post(AUTH, data={"grant_type": "client_credentials",
                                  "client_id": os.environ["TDX_CLIENT_ID"].strip(),
                                  "client_secret": os.environ["TDX_CLIENT_SECRET"].strip()}, timeout=30)
    r.raise_for_status()
    return r.json()["access_token"]


def grab(tok: str, path: str, key: str | None, name: str, now: datetime) -> int:
    r = requests.get(BASE + path, params={"$format": "JSON", "$top": 100000},
                     headers={"Authorization": f"Bearer {tok}"}, timeout=60)
    r.raise_for_status()
    j = r.json()
    rows = j.get(key, []) if (key and isinstance(j, dict)) else j
    df = pd.json_normalize(rows).assign(collected_at_utc=now.isoformat(timespec="seconds"))
    f = OUT / f"{name}_{now.astimezone().strftime('%Y-%m-%d')}.csv"
    df.to_csv(f, mode="a", header=not f.exists(), index=False, encoding="utf-8")
    return len(df)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc)
    t = token()
    n1 = grab(t, "/v1/Parking/OffStreet/ParkingAvailability/City/Taoyuan", "ParkingAvailabilities", "parking", now)
    n2 = grab(t, "/v2/Bike/Availability/City/Taoyuan", None, "youbike", now)
    print(f"{now:%Y-%m-%dT%H:%MZ} parking={n1} youbike={n2}")
