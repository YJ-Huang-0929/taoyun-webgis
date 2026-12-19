"""
從 data/raw/ 重建網站用的資料檔 docs/data/*.js。

用法（在 repo 根目錄）：
    pip install pandas shapely
    python scripts/build_data.py

輸出（皆為 `window.__TAOYUN_xxx = {...};` 形式，讓 docs/index.html 用 <script src> 載入，
直接雙擊開檔或放到 GitHub Pages 都能運作）：
    docs/data/heatmap.js   熱度照片點、等時圈、旅館、生物目擊
    docs/data/ext.js       即時交通快照、歷史圖層清單、景點池、走讀路線
    docs/data/photos.js    照片圖冊（Flickr）、走讀各站照片、舊街區老照片
    docs/data/stations.js  等時圈內的 YouBike／公車／機捷站
    docs/data/attractions.js  全桃園景點（見 build_attractions.py）
"""
from __future__ import annotations

import json
import math
import re
from math import asin, cos, radians, sin, sqrt
from pathlib import Path

import pandas as pd
from shapely.geometry import Point, shape

from build_attractions import build_attractions

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "docs" / "data"
OUT.mkdir(parents=True, exist_ok=True)

ORIGIN = (121.2327, 25.0812)  # 等時圈原點：桃園國際機場
YEARS = [2022, 2023, 2024, 2025, 2026]


def km(lon1, lat1, lon2, lat2):
    lon1, lat1, lon2, lat2 = map(radians, [lon1, lat1, lon2, lat2])
    a = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    return 6371 * 2 * asin(sqrt(a))


def clean(v):
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return None
    return v


def write_js(name: str, var: str, obj) -> None:
    text = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    (OUT / name).write_text(f"window.{var}={text};\n", encoding="utf-8")
    print(f"  {name}: {len(text) / 1e3:,.0f} KB")


# ---------------------------------------------------------------- heatmap.js
def cc_gallery():
    """圖冊中 CC 授權的照片（All Rights Reserved 不放圖，只留連結）"""
    g = pd.read_csv(RAW / "extended" / "H_photos" / "gallery_flickr.csv")
    return g[(g.license_id != 0) & g.ok]


def build_heatmap():
    src = RAW / "flickr" / "flickr_airport_drive15_2022_2026.csv"
    if not src.exists():
        print(f"  heatmap.js: 找不到 {src.relative_to(ROOT)}，沿用現有檔案（原始 Flickr 資料不進 repo，見 README）")
        return
    d = pd.read_csv(src)
    # 去識別化：攝影者帳號換成依照片數排序的流水號，不輸出帳號本身；
    # 照片 ID 只保留圖冊用得到的 CC 照片，其餘填 0
    owner = d.url.str.extract(r"photos/([^/]+)/")[0]
    code = {o: i for i, o in enumerate(owner.value_counts().index)}
    keep = set(cc_gallery().photo_id.astype("int64"))
    day0 = pd.Timestamp("2022-01-01")
    days = (pd.to_datetime(d.taken) - day0).dt.days
    pts = [[round(r.lon * 1e5), round(r.lat * 1e5), code[o], int(r.taken[:4]) - YEARS[0],
            int(r.photo_id) if int(r.photo_id) in keep else 0, int(dd)]
           for r, o, dd in zip(d.itertuples(), owner, days)]

    g = json.loads((RAW / "taoyuan_airport_isochrones.geojson").read_text(encoding="utf-8"))
    iso = [{"name": f["properties"]["layer_name"], "profile": f["properties"]["profile"], "min": f["properties"]["minutes"],
            "color": f["properties"]["color"], "dash": f["properties"]["dash_array"],
            "ring": [[round(x, 5), round(y, 5)] for x, y in f["geometry"]["coordinates"][0]]} for f in g["features"]]

    h = pd.read_csv(RAW / "heatmap_extra" / "hotels_near_top5.csv")
    hotels = [{"name": r["name"], "lon": r.lon, "lat": r.lat, "address": r.address, "tel": str(r.tel)} for _, r in h.iterrows()]

    write_js("heatmap.js", "__TAOYUN_DATA", {"pts": pts, "iso": iso, "hot": hotels, "bio": build_bio()})


def build_bio():
    o = pd.read_csv(RAW / "biodiversity" / "observations.csv")
    groups = {"鳥類": 0, "昆蟲": 1, "植物": 2, "被子植物": 2, "兩棲類": 3, "爬蟲類": 3, "哺乳類": 4, "蛛形綱": 4, "軟體動物": 4, "真菌": 4}
    o["g"] = o.group.map(groups).fillna(4).astype(int)
    o["zh"] = o.name_zh.fillna("").astype(str)
    o["sci"] = o.scientific_name.fillna("").astype(str)
    o["key"] = o.sci.where(o.sci != "", o.zh)
    sp = (o.groupby("key").agg(zh=("zh", lambda s: next((x for x in s if x), "")), sci=("sci", "first"), n=("key", "size"))
            .sort_values("n", ascending=False).reset_index())
    idx = {k: i for i, k in enumerate(sp.key)}
    src = {"iNaturalist": 0}
    rows = []
    for r in o.itertuples():
        s = "iNaturalist" if r.source == "iNaturalist" else (r.rights_holder if isinstance(r.rights_holder, str) else "TBIA")
        src.setdefault(s, len(src))
        rid = r.record_id.split(":", 1)[1]
        rows.append([round(r.lon * 1e5), round(r.lat * 1e5), int(r.g), int(r.month) if not math.isnan(r.month) else 0,
                     int(r.year) if not math.isnan(r.year) else 0, idx[r.key], src[s], 1 if isinstance(r.coord_note, str) else 0,
                     int(rid) if r.source == "iNaturalist" else 0, r.date if isinstance(r.date, str) else ""])
    meta = json.loads((RAW / "biodiversity" / "meta.json").read_text(encoding="utf-8"))
    return {"groups": ["鳥類", "昆蟲", "植物", "兩棲・爬蟲", "其他"], "groupNote": {"4": "哺乳類、蛛形綱、軟體動物、真菌"},
            "species": [[a, b] for a, b in zip(sp.zh, sp.sci)], "sources": list(src),
            "collected": meta["collected_at_utc"][:10], "rows": rows}


# ---------------------------------------------------------------- ext.js
def build_ext():
    E = RAW / "extended"
    b = pd.read_csv(E / "A_realtime" / "bus_stops_eta.csv")
    y = pd.read_csv(E / "A_realtime" / "youbike.csv")
    p = pd.read_csv(E / "A_realtime" / "parking.csv")
    collected = pd.to_datetime(b.collected_at_utc.iloc[0], utc=True).tz_convert("Asia/Taipei").strftime("%Y-%m-%d %H:%M")
    rt = {"collected": collected,
          "bus": [[r.name, round(r.lon, 5), round(r.lat, 5), int(r.hotspot_rank), int(r.distance_m), clean(r.eta) or ""] for r in b.itertuples()],
          "bike": [[r.name.replace("YouBike2.0_", ""), round(r.lon, 5), round(r.lat, 5), int(r.hotspot_rank), int(r.distance_m),
                    clean(r.capacity), clean(r.available_rent), clean(r.available_return)] for r in y.itertuples()],
          "park": [[r.name, round(r.lon, 5), round(r.lat, 5), int(r.hotspot_rank), int(r.distance_m), clean(r.total_spaces),
                    clean(r.available_spaces)] for r in p.itertuples()]}

    e = pd.read_csv(E / "E_timemachine" / "tile_layers.csv")
    layers = [{"id": r.id, "t": r.title, "y": None if pd.isna(r.year_guess) else int(r.year_guess), "u": r.xyz_url,
               "g": "桃園專題圖", "z": int(min(r.max_zoom, 19))} for r in e[e.source == "sinica_taoyuan"].itertuples()]
    for r in e[e.source == "sinica_tileserver"].itertuples():
        if r.id.startswith("Admin") or pd.isna(r.year_guess):
            continue
        if any(k in r.title for k in ["堡圖", "地形圖", "航照", "經建", "像片", "影像"]):
            layers.append({"id": r.id, "t": r.title, "y": int(r.year_guess), "u": r.xyz_url, "g": "全臺歷史圖", "z": int(min(r.max_zoom, 19))})
    layers.sort(key=lambda d: (d["g"], d["y"] or 0))

    d = pd.read_csv(E / "D_itinerary" / "pois_themed.csv")
    pois = [[r.name, round(r.lon, 5), round(r.lat, 5), r.themes, int(r.stay_min), r.source, (clean(r.address) or "")[:60]] for r in d.itertuples()]

    walk = json.loads((E / "G_walk" / "walk_route_draft.geojson").read_text(encoding="utf-8"))
    for f in walk["features"]:
        if f["geometry"]["type"] == "LineString":
            f["geometry"]["coordinates"] = [[round(x, 5), round(y, 5)] for x, y in f["geometry"]["coordinates"]]
    write_js("ext.js", "__TAOYUN_EXT", {"rt": rt, "layers": layers, "pois": pois, "walk": walk})


# ---------------------------------------------------------------- photos.js
OLD_EXCLUDE = re.compile(r"半身照|主筆|道德經|回憶|書法|摘句|肖像|照片集|證書|收據|祭文|木盒|茶業一班|茶葉發展圖|台灣之茶|製造|報告表|移工|分布圖|茶園更新")


def build_photos():
    H = RAW / "extended" / "H_photos"
    g = pd.read_csv(H / "gallery_flickr.csv")
    gal = {str(r.photo_id): [r.url_large, r.url_thumb, r.owner, r.license, r.title if isinstance(r.title, str) else "", r.page_url]
           for r in cc_gallery().itertuples()}
    # All Rights Reserved：不顯示圖片，只給「到 Flickr 看」的連結
    arr = {}
    for r in g[(g.license_id == 0) & g.ok].itertuples():
        arr.setdefault(int(r.rank), []).append([r.page_url, str(r.date_taken)[:10]])

    cm = pd.read_csv(H / "walk_stop_photos_commons.csv")
    cm["kw"] = cm["match"].str.startswith("關鍵字")
    author = lambda v: re.sub(r"\s+", " ", str(clean(v) or ""))[:60]
    stops = {}
    for o, grp in cm[cm.stop_order > 0].groupby("stop_order"):
        grp = grp.sort_values(["kw", "distance_m"], ascending=[False, True]).drop_duplicates("thumb_url").head(14)
        stops[int(o)] = [{"t": r.title.rsplit(".", 1)[0], "y": clean(r.year), "u": r.thumb_url, "p": r.page_url, "a": author(r.author),
                          "l": clean(r.license) or "", "m": r.match, "s": "Wikimedia Commons"} for r in grp.itertuples()]
    old = []
    for r in cm[cm.stop_order == 0].itertuples():
        if re.search(r"Taihoku|台北車站|cropped", r.title):
            continue
        old.append({"t": r.title.rsplit(".", 1)[0], "y": clean(r.year), "u": r.thumb_url, "p": r.page_url, "a": author(r.author),
                    "l": clean(r.license) or "", "s": "Wikimedia Commons", "d": ""})
    t = pd.read_csv(H / "walk_stop_photos_tcmb.csv")
    for r in t.itertuples():
        if OLD_EXCLUDE.search(str(r.title)) or not isinstance(r.thumb_url, str):
            continue
        old.append({"t": r.title, "y": clean(r.year), "u": r.thumb_url, "p": clean(r.page_url) or "", "a": clean(r.author) or "",
                    "l": clean(r.license) or "", "s": "國家文化記憶庫", "d": (clean(r.description) or "")[:120]})
    old = sorted([o for o in old if o["y"] and o["y"] < 1990], key=lambda o: o["y"])
    write_js("photos.js", "__TAOYUN_PHOTOS", {"gal": gal, "arr": arr, "stops": stops, "old": old})


# ---------------------------------------------------------------- stations.js
def build_stations():
    C = RAW / "extended" / "C_routing"
    g = json.loads((RAW / "taoyuan_airport_isochrones.geojson").read_text(encoding="utf-8"))
    Z = {f["properties"]["layer_name"]: shape(f["geometry"]) for f in g["features"]}
    order = ["步行 30 分鐘", "步行 60 分鐘", "開車 10 分鐘", "開車 15 分鐘", "開車 30 分鐘"]
    mask = lambda x, y: sum(1 << i for i, n in enumerate(order) if Z[n].covers(Point(x, y)))

    bike = []
    for s in json.loads((C / "bike_station.json").read_text(encoding="utf-8")):
        p = s["StationPosition"]; x, y = p["PositionLon"], p["PositionLat"]; m = mask(x, y)
        if m:
            bike.append([s["StationUID"], s["StationName"]["Zh_tw"].replace("YouBike2.0_", ""), round(x, 5), round(y, 5),
                         s.get("BikesCapacity"), m, round(km(*ORIGIN, x, y), 2), (s.get("StationAddress") or {}).get("Zh_tw", "")])

    stops = {}
    for r in json.loads((C / "bus_stop_of_route.json").read_text(encoding="utf-8")):
        for st in r["Stops"]:
            p = st["StopPosition"]
            d = stops.setdefault((st["StopName"]["Zh_tw"], st.get("StationID") or st["StopUID"]),
                                 {"n": st["StopName"]["Zh_tw"], "x": p["PositionLon"], "y": p["PositionLat"], "r": set(), "u": set()})
            d["r"].add(r["RouteName"]["Zh_tw"]); d["u"].add(st["StopUID"])
    raw_bus = []
    for d in stops.values():
        m = mask(d["x"], d["y"])
        if m:
            raw_bus.append([sorted(d["u"])[0], d["n"], round(d["x"], 5), round(d["y"], 5), set(d["r"]), m, round(km(*ORIGIN, d["x"], d["y"]), 2)])
    # 同名、相距 150 m 內的去回程站牌合併為一站（依離機場距離由近到遠處理）
    raw_bus.sort(key=lambda r: r[6])
    bus, byname = [], {}
    for r in raw_bus:
        grp = byname.setdefault(r[1], [])
        hit = next((b for b in grp if km(b[2], b[3], r[2], r[3]) < 0.15), None)
        if hit:
            hit[4] |= r[4]; hit[5] |= r[5]
        else:
            grp.append(r); bus.append(r)
    for r in bus:
        rs = sorted(r[4], key=lambda s: (len(s), s)); r[4] = "、".join(rs); r.append(len(rs))

    metro = []
    for s in json.loads((C / "metro_station.json").read_text(encoding="utf-8")):
        p = s["StationPosition"]; x, y = p["PositionLon"], p["PositionLat"]; m = mask(x, y)
        if m:
            metro.append([s["StationID"], s["StationName"]["Zh_tw"], round(x, 5), round(y, 5), "機場捷運", m, round(km(*ORIGIN, x, y), 2)])

    write_js("stations.js", "__TAOYUN_STATIONS", {"zones": order, "bike": sorted(bike, key=lambda r: r[6]),
                                                   "bus": sorted(bus, key=lambda r: r[6]), "metro": sorted(metro, key=lambda r: r[6])})


if __name__ == "__main__":
    print("建置 docs/data/ …")
    build_heatmap()
    build_ext()
    build_photos()
    build_stations()
    build_attractions()
    print("完成")
