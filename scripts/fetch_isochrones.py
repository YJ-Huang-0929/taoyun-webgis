"""
用 openrouteservice（HeiGIT）預先計算各景點的等時圈，網站只讀結果，金鑰不會出現在網頁裡。

金鑰放環境變數 ORS_API_KEY（Colab 用左側「金鑰」），不要寫進程式或 commit。
    python scripts/fetch_isochrones.py            # 全部景點，前 10 名優先
    python scripts/fetch_isochrones.py top10      # 只算前 10 名

輸出：docs/data/isochrones.js（前 10 名＋已完成清單）、docs/data/iso/<景點 id>.js（其餘景點，點到才載入）
免費額度用完會自動停下並保留進度，隔天重跑會接著算。
"""
import json
import os
import sys
import time
from datetime import date
from pathlib import Path

import requests
from shapely.geometry import mapping, shape

API = "https://api.heigit.org/openrouteservice/v2/isochrones/"     # 舊網址 api.openrouteservice.org 已於 2026-11-24 停用
PROFILES = {"auto": ("driving-car", [10, 15, 30]), "bicycle": ("cycling-regular", [10, 20, 30]), "pedestrian": ("foot-walking", [10, 20, 30])}
BATCH = 5            # ORS 每次最多 5 個地點
GAP = 3.5            # 秒；低於每分鐘 20 次的上限
SIMPLIFY = 0.0003    # 約 30 m，縮小檔案


class QuotaReached(Exception):
    pass


class BadLocation(Exception):
    pass


def call(key, profile, pts, minutes):
    for k in range(5):
        time.sleep(GAP)
        try:
            r = requests.post(API + profile, timeout=90, headers={"Authorization": key, "Content-Type": "application/json"},
                              json={"locations": pts, "range": [m * 60 for m in minutes], "range_type": "time"})
        except (requests.ConnectionError, requests.Timeout) as e:
            print("  連線問題，重試：", type(e).__name__); time.sleep(10 * (k + 1)); continue
        if r.ok:
            return r.json()["features"]
        msg = r.text[:200].replace(key, "***")
        if r.status_code == 401:
            raise SystemExit("金鑰無效或沒帶到（HTTP 401）：確認 ORS_API_KEY 是在 https://account.heigit.org 申請的 key")
        if r.status_code == 403:
            if "quota" in msg.lower():
                raise QuotaReached("今天的額度用完")
            raise SystemExit(f"金鑰沒有權限（HTTP 403）：{msg}")
        if "3099" in msg or "Unable to build" in msg:
            raise BadLocation(msg)
        if r.status_code == 429 or r.status_code >= 500 and k < 2:
            print(f"  HTTP {r.status_code}，等 {30 * (k + 1)} 秒"); time.sleep(30 * (k + 1)); continue
        if r.status_code in (400, 404) or r.status_code >= 500:
            raise BadLocation(msg)                                    # 例如景點離道路太遠
        raise SystemExit(f"HTTP {r.status_code}：{msg}")
    raise QuotaReached("持續被限流或連不上")


def tidy(g):
    s = shape(g).simplify(SIMPLIFY, preserve_topology=True)
    rnd = lambda c: [rnd(x) for x in c] if isinstance(c[0], (list, tuple)) else [round(c[0], 5), round(c[1], 5)]
    m = mapping(s)
    return {"type": m["type"], "coordinates": rnd(m["coordinates"])}


def main(attractions, top, key, data_dir, scope="all"):
    """attractions: {id: (lon, lat)}；top: 前 10 名的 id"""
    iso = Path(data_dir) / "iso"; iso.mkdir(parents=True, exist_ok=True)
    read = lambda f: json.loads(f.read_text(encoding="utf-8").split('"]=', 1)[1].rstrip().rstrip(";"))
    done = {}
    for f in iso.glob("*.js"):
        d = read(f)
        if d["at"] == list(attractions.get(f.stem, ())):              # 座標改過就重算
            done[f.stem] = d
    order = list(dict.fromkeys(top + ([] if scope == "top10" else list(attractions))))
    failed, stop = [], ""

    def put(i, mode, feats):
        d = done.setdefault(i, {"at": list(attractions[i]), "m": {}})
        d["m"][mode] = sorted(({"t": round(f["properties"]["value"] / 60), "g": tidy(f["geometry"])} for f in feats), key=lambda r: r["t"])
        (iso / f"{i}.js").write_text(f'(window.__TAOYUN_ISO1=window.__TAOYUN_ISO1||{{}})["{i}"]=' + json.dumps(d, separators=(",", ":")) + ";\n", encoding="utf-8")

    try:
        # 先算完前 10 名的三種方式，再算其餘
        for group in (top, [i for i in order if i not in top]):
            for mode, (profile, mins) in PROFILES.items():
                todo = [i for i in group if mode not in done.get(i, {}).get("m", {})]
                for k in range(0, len(todo), BATCH):
                    ids = todo[k:k + BATCH]
                    try:
                        feats = call(key, profile, [list(attractions[i]) for i in ids], mins)
                        for n, i in enumerate(ids):
                            put(i, mode, [f for f in feats if f["properties"]["group_index"] == n])
                    except BadLocation:                               # 一批裡有一點算不出來：改成逐點
                        for i in ids:
                            try: put(i, mode, call(key, profile, [list(attractions[i])], mins))
                            except BadLocation as e: failed.append(i); print("  算不出：", i, profile, str(e)[:100])
                    print(f"{profile}：{min(k + BATCH, len(todo))}/{len(todo)}")
    except QuotaReached as e:
        stop = str(e)
    full = [i for i in attractions if i in done and done[i]["m"]]
    out = {"src": "openrouteservice", "date": date.today().isoformat(), "ids": full, "data": {i: done[i] for i in top if i in done}}
    (Path(data_dir) / "isochrones.js").write_text("window.__TAOYUN_ISO=" + json.dumps(out, separators=(",", ":")) + ";\n", encoding="utf-8")
    left = sum(mode not in done.get(i, {}).get("m", {}) for i in order for mode in PROFILES) - len(failed)
    print(f"\n完成 {len(full)} 個景點" + (f"，{len(failed)} 組算不出（通常是離道路太遠）" if failed else "") +
          (f"\n{stop}，還剩 {left} 組。已完成的可以先用，明天重跑會接著算。" if stop else ""))
    return left


if __name__ == "__main__":
    DATA = Path(__file__).resolve().parents[1] / "docs" / "data"
    if not os.getenv("ORS_API_KEY"):
        raise SystemExit("請先設定環境變數 ORS_API_KEY")
    T = json.loads((DATA / "attractions.js").read_text(encoding="utf-8").split("=", 1)[1].rstrip().rstrip(";"))
    main({r[0]: (r[3], r[4]) for r in T["rows"]}, [h["id"] for h in T["hot"][:10]], os.environ["ORS_API_KEY"].strip(), DATA, sys.argv[1] if len(sys.argv) > 1 else "all")
