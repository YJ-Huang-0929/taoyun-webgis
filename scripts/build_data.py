"""
從 data/raw/ 重建網站用的資料檔 docs/data/*.js。

用法（在 repo 根目錄）：
    pip install pandas shapely
    python scripts/build_data.py

輸出（皆為 `window.__TAOYUN_xxx = {...};` 形式，讓 docs/index.html 用 <script src> 載入，
直接雙擊開檔或放到 GitHub Pages 都能運作）：
    docs/data/ext.js          歷史圖層清單、走讀路線
    docs/data/photos.js       走讀各站照片、舊街區老照片
    docs/data/attractions.js  341 個景點、前 10 名排行、周邊設施與照片（build_attractions.py）
    docs/data/city_photos.js  全市 Flickr 照片點（已去識別化）
    docs/data/bio.js          全市 iNaturalist 點位（捲到該區塊才載入）
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

import pandas as pd

from build_attractions import build_attractions

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "docs" / "data"
OUT.mkdir(parents=True, exist_ok=True)

def clean(v):
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return None
    return v


def write_js(name: str, var: str, obj) -> None:
    text = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    (OUT / name).write_text(f"window.{var}={text};\n", encoding="utf-8")
    print(f"  {name}: {len(text) / 1e3:,.0f} KB")


# ---------------------------------------------------------------- ext.js
def build_ext():
    E = RAW / "extended"
    e = pd.read_csv(E / "E_timemachine" / "tile_layers.csv")
    layers = [{"id": r.id, "t": r.title, "y": None if pd.isna(r.year_guess) else int(r.year_guess), "u": r.xyz_url,
               "g": "桃園專題圖", "z": int(min(r.max_zoom, 19))} for r in e[e.source == "sinica_taoyuan"].itertuples()]
    for r in e[e.source == "sinica_tileserver"].itertuples():
        if r.id.startswith("Admin") or pd.isna(r.year_guess):
            continue
        if any(k in r.title for k in ["堡圖", "地形圖", "航照", "經建", "像片", "影像"]):
            layers.append({"id": r.id, "t": r.title, "y": int(r.year_guess), "u": r.xyz_url, "g": "全臺歷史圖", "z": int(min(r.max_zoom, 19))})
    layers.sort(key=lambda d: (d["g"], d["y"] or 0))

    walk = json.loads((E / "G_walk" / "walk_route_draft.geojson").read_text(encoding="utf-8"))
    for f in walk["features"]:
        if f["geometry"]["type"] == "LineString":
            f["geometry"]["coordinates"] = [[round(x, 5), round(y, 5)] for x, y in f["geometry"]["coordinates"]]
    write_js("ext.js", "__TAOYUN_EXT", {"layers": layers, "walk": walk})


# ---------------------------------------------------------------- photos.js
OLD_EXCLUDE = re.compile(r"半身照|主筆|道德經|回憶|書法|摘句|肖像|照片集|證書|收據|祭文|木盒|茶業一班|茶葉發展圖|台灣之茶|製造|報告表|移工|分布圖|茶園更新")


def build_photos():
    H = RAW / "extended" / "H_photos"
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
    write_js("photos.js", "__TAOYUN_PHOTOS", {"stops": stops, "old": old})



if __name__ == "__main__":
    print("建置 docs/data/ …")
    build_ext()
    build_photos()
    build_attractions()
    print("完成")
