"""
全桃園景點：data/raw/attractions/（notebooks/05 的輸出）→ docs/data/attractions.js

可單獨執行：python scripts/build_attractions.py；build_data.py 也會呼叫。

整理規則：
- 熱度與排行：合併景點周邊與機場範圍兩份 Flickr 資料；500 m 內的景點併為一區，攝影者不重複計算
- IG：去掉「只是順帶提到」的誤配；一篇貼文提到多個景點時標出數量，不加總讚數
- 照片：只用可再利用的授權（Commons、Flickr CC）
- 停車場：市府、TDX 同一處（80 m 內）只留一筆，優先用有車位數的；OSM 只補兩者都沒有的地方
- 公車站：同名、150 m 內的去回程站牌合併
"""
from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "attractions"
OUT = ROOT / "docs" / "data" / "attractions.js"

MERGE_M = 500                 # 熱度排行合併距離
PHOTO_M = 480                 # 照片算進景點的距離。抓取時設 0.3，Flickr 實際以英里計（約 483 m）
HOT_NAMES = {"1379": "桃園國際機場", "1118": "青埔（華泰・Xpark・高鐵站）", "395": "大溪老城區", "1424": "桃園舊城區（火車站前）",
             "967": "中壢舊城區（中平路）", "1266": "桃園藝文特區", "2184": "A19 體育園區（棒球場・會展中心）", "314": "永安漁港",
             "12": "桃園忠烈祠（桃園神社）", "1614": "橫山書法藝術館", "332": "龍潭大池", "1185": "角板山"}
STAY = {"歷史": 45, "生態": 60, "網紅": 60, "其他": 40}
SEASONS = ["春", "夏", "秋", "冬"]
GROUPS = ["鳥類", "昆蟲", "植物", "兩棲類", "爬蟲類", "哺乳類", "魚類"]
PER_GROUP = {"鳥類": 4, "昆蟲": 3, "植物": 3}          # 每季每類列幾種，其他類 1 種
THEME_FIX = {  # 關鍵字判斷不出來的，人工指定
    "網紅": ["統領廣場", "小人國", "羅浮溫泉", "龍情‧魔幻豆子主題館", "祥儀機器人夢工廠", "利百代彩筆文創館", "雄獅文具想像力製造所", "大平紅橋", "大溪老茶廠", "桃園市立圖書館總館"],
    "生態": ["三民蝙蝠洞", "小烏來風景特定區", "後慈湖", "爺亨梯田", "乳姑山", "觀音濱海遊憩區", "新屋綠色走廊", "頭寮大池賞鳥", "中庄調整池", "溪口台地", "阿姆坪薑母島",
            "三坑水鄉休閒農業區", "大北坑休閒農業區", "三合院香草園", "竹圍漁港", "三龜戲水", "大溪月眉至龍潭三坑水岸觀光綠廊"],
    "歷史": ["大溪普濟堂", "角板山行館", "角板山、三星警備道", "蘆竹大夫第", "新屋百年石滬群", "大溪橋", "舊百吉隧道", "大慶洞", "福源茶廠", "龍岡國旗屋", "比亞外部落", "溪口部落", "北橫三橋（羅浮橋、復興橋、巴陵橋）"],
}
IG_EXCLUDE = {("1454", "3844037422116089881")}       # 貼文主題是逐浪天梯，觀新藻礁只是順帶提到
COMMONS_EXCLUDE = re.compile(r"段祺瑞|副總統|總統|市長|立委")  # 與景點無關的人物照


def rd(path, **kw):
    return pd.read_csv(RAW / path, low_memory=False,
                       dtype={"id": str, "attraction_id": str, "near_ids": str, "nearest_id": str, "post_id": str, "photo_id": str, "owner": str}, **kw)


def meters(lon1, lat1, lon2, lat2):
    return np.hypot((np.asarray(lon1) - lon2) * 100970, (np.asarray(lat1) - lat2) * 110770)


def s(v, n=None):
    v = "" if v is None or (isinstance(v, float) and np.isnan(v)) else str(v).strip()
    return v[:n] if n else v


def i(v):
    return None if pd.isna(v) else int(v)


def load_attractions():
    a = rd("attractions_summary.csv")
    old = ROOT / "data" / "raw" / "extended" / "D_itinerary" / "pois_themed.csv"
    if old.exists():                      # 舊景點池的主題參考了景點介紹，比只看名稱準；有就合併
        o = pd.read_csv(old); o = dict(zip(o["name"], o["themes"]))
        a["themes"] = [t if t != "其他" else o.get(n, t) for n, t in zip(a["name"], a["themes"])]
    a.loc[a["name"].str.contains("木藝生態博物館"), "themes"] = "歷史"      # 「生態博物館」不是自然生態
    fix = {n: t for t, ns in THEME_FIX.items() for n in ns}
    a["themes"] = [fix.get(n, t) if t == "其他" else t for n, t in zip(a["name"], a["themes"])]
    force = {"桃園新光影城": "網紅", "KIRI 國際原住民族文創園區": "歷史", "大園區華興池生態埤塘公園": "生態"}      # 介紹文字造成的誤判
    a["themes"] = [force.get(n, t) for n, t in zip(a["name"], a["themes"])]
    f = RAW / "extra_attractions.csv"
    if f.exists():
        e = pd.read_csv(f); e["id"] = [f"X{k + 1}" for k in range(len(e))]
        missing = e[e.lon.isna() | e.lat.isna()]
        for n in missing["name"]:
            print(f"  注意：「{n}」還沒有座標，未放上地圖（填 data/raw/attractions/extra_attractions.csv）")
        e = e.dropna(subset=["lon", "lat"])
        if len(e):
            a = pd.concat([a, e.drop(columns=["ig_keyword"])], ignore_index=True)
    return a


def city_photos():
    """全市 Flickr 照片點 [經度e5, 緯度e5, 攝影者代號, 2022-01-01 起第幾天] → docs/data/city_photos.js

    合併兩份資料：景點約 480 m 內（2022-01 ~ 2026-12-19）＋機場開車 15 分鐘範圍（~ 2026-11-14）。
    兩份的攝影者代號不同，用「同座標、同一天」的照片對出同一人；重複的照片只算一次。
    原始逐張檔不進 repo，沒有時沿用現有的 city_photos.js。
    """
    out, src = ROOT / "docs" / "data" / "city_photos.js", RAW / "photos" / "flickr_points.csv"
    if not src.exists():
        return json.loads(out.read_text(encoding="utf-8").split("=", 1)[1].rstrip().rstrip(";"))
    p = rd("photos/flickr_points.csv").drop_duplicates("photo_id")
    day = (pd.to_datetime(p.date_taken).dt.normalize() - pd.Timestamp("2022-01-01")).dt.days
    new = Counter(zip((p.lon * 1e5).round().astype(int), (p.lat * 1e5).round().astype(int), day, p.photographer.str[1:].astype(int)))
    old = [tuple(q) for q in json.loads((ROOT / "data" / "raw" / "flickr" / "airport_points_deid.json").read_text())]
    at = defaultdict(set)
    for x, y, d, o in new: at[(x, y, d)].add(o)
    vote = defaultdict(Counter)
    for x, y, o, d in old:
        for w in at.get((x, y, d), ()): vote[o][w] += 1
    top = max(k[3] for k in new) + 1
    same = {o: v.most_common(1)[0][0] for o, v in vote.items()}
    oldc = Counter((x, y, d, same.get(o, top + o)) for x, y, o, d in old)
    rows = [[int(x), int(y), int(o), int(d)] for (x, y, d, o), n in (new | oldc).items() for _ in range(n)]   # | 取較大的張數
    code = {o: i for i, (o, _) in enumerate(Counter(q[2] for q in rows).most_common())}
    rows = sorted([x, y, code[o], d] for x, y, o, d in rows)
    out.write_text("window.__TAOYUN_PTS=" + json.dumps(rows, separators=(",", ":")) + ";\n", encoding="utf-8")
    print(f"  city_photos.js: {len(rows):,} 張、{len(code)} 位攝影者")
    return rows


def hot_clusters(a, pts):
    """依不重複攝影者排行，500 m 內的景點併為一區；回傳（排行, 每景點人數）"""
    P = np.array(pts); X, Y = P[:, 0] / 1e5, P[:, 1] / 1e5; yr = pd.Timestamp("2022-01-01") + pd.to_timedelta(P[:, 3], unit="D"); yr = yr.year.values
    near = {k: meters(X, Y, x, y) <= PHOTO_M for k, x, y in zip(a.id, a.lon, a.lat)}
    uniq = {k: len(set(P[m, 2])) for k, m in near.items()}
    pos = a.set_index("id")[["lon", "lat"]]; out = []
    for k in sorted(uniq, key=lambda x: -uniq[x]):
        hit = next((c for c in out if meters(pos.lon[k], pos.lat[k], pos.lon[c["id"]], pos.lat[c["id"]]) <= MERGE_M), None)
        if hit: hit["ids"].append(k)
        else: out.append({"id": k, "ids": [k]})
    nm = a.set_index("id")["name"]
    for c in out:
        m = np.logical_or.reduce([near[k] for k in c["ids"]])
        c["u"], c["n"] = len(set(P[m, 2])), int(m.sum())
        c["y"] = [[len(set(P[m & (yr == y), 2])), int((m & (yr == y)).sum())] for y in range(2022, 2027)]
        key = next((k for k in HOT_NAMES if k in c["ids"]), c["id"])      # 有慣用名稱的區，以代表景點為中心
        c["id"], c["name"] = key, HOT_NAMES.get(key, nm[key]); c["ids"] = [key] + [k for k in c["ids"] if k != key]
    return sorted(out, key=lambda c: (-c["u"], -c["n"]))[:40], uniq


def bio_points():
    """全市 iNaturalist 點位 → docs/data/bio.js（捲到該區塊才載入）。原始檔不進 repo，沒有時沿用現有檔案"""
    src = RAW / "biodiversity" / "inat_points.csv"
    if not src.exists(): return
    d = rd("biodiversity/inat_points.csv").dropna(subset=["scientific_name", "month"])
    G = ["鳥類", "昆蟲", "植物", "兩棲・爬蟲", "其他"]; gm = {"鳥類": 0, "昆蟲": 1, "植物": 2, "兩棲類": 3, "爬蟲類": 3}
    names, idx, rows = [], {}, []
    for r in d.itertuples():
        if r.scientific_name not in idx:
            idx[r.scientific_name] = len(names); names.append([re.split(r"[(（]", s(r.name_zh))[0].strip(), r.scientific_name])
        rows.append([round(r.lon * 1e5), round(r.lat * 1e5), gm.get(r.group, 4), int(r.month), idx[r.scientific_name], int(r.record_id.split(":")[1]), s(r.date)])
    t = json.dumps({"groups": G, "species": names, "rows": rows}, ensure_ascii=False, separators=(",", ":"))
    (ROOT / "docs" / "data" / "bio.js").write_text(f"window.__TAOYUN_BIO={t};\n", encoding="utf-8")
    print(f"  bio.js: {len(t.encode()) / 1e6:.1f} MB，{len(rows):,} 筆")


def photos(a):
    """每景點最多 6 張，輪流取 Commons 與 Flickr CC"""
    cc, full = RAW / "photos" / "flickr_gallery_cc.csv", RAW / "photos" / "flickr_gallery.csv"
    if full.exists():                     # 完整圖冊含 All Rights Reserved，不進 repo；另存只有 CC 的版本
        g = rd("photos/flickr_gallery.csv"); g[g.license_id != 0].to_csv(cc, index=False, encoding="utf-8-sig")
    f = rd("photos/flickr_gallery_cc.csv"); c = rd("photos/commons_photos.csv")
    c = c[~(c.title.fillna("") + c.description.fillna("")).str.contains(COMMONS_EXCLUDE) & c.license.notna()].copy()
    c["m"] = c.match.str.extract(r"附近 (\d+)")[0].astype(float)
    name = a.set_index("id")["name"].to_dict()
    key = {k: re.split(r"[、_﹣（(]", v)[0].strip() for k, v in name.items()}
    c["named"] = [key.get(k, "\0") in (s(t) + s(d)) for k, t, d in zip(c.attraction_id, c.title, c.description)]
    c = c[c.named | (c.m <= 150)].sort_values(["named", "m"], ascending=[False, True])
    strip = lambda u: s(u).split("?utm_")[0]
    out = {}
    for k in a.id:
        A = [[strip(r.thumb_url), re.sub(r"\.\w{3,4}$", "", s(r.title))[:60], s(r.author, 50), s(r.license), s(r.page_url), "Commons", i(r.year), None if r.named else i(r.m)]
             for r in c[c.attraction_id == k].head(6).itertuples()]
        B = [[s(r.url_large) or s(r.url_thumb), s(r.title, 60) or "（無標題）", s(r.author, 50), s(r.license), s(r.page_url), "Flickr", int(s(r.date_taken)[:4]), None]
             for r in f[f.attraction_id == k].head(4).itertuples()]
        take = (A[:4] + B + A[4:])[:6]
        if take: out[k] = take
    return out


def species(a):
    t = rd("biodiversity/top_species.csv").dropna(subset=["species", "scientific_name"])
    t = t[t.group.isin(GROUPS) & t.season.isin(SEASONS) & ~t.species.str.contains(r"[科屬目綱]$") & t.scientific_name.str.contains(" ")]
    t = t[t.species != t.scientific_name]                       # 沒有中文名的不列
    t["species"] = t.species.str.split(r"[(（]").str[0].str.strip()
    names, idx, out = [], {}, {}
    t["quota"] = t.group.map(lambda g: PER_GROUP.get(g, 1))
    t = t.sort_values("records", ascending=False); t = t[t.groupby(["id", "season", "group"]).cumcount() < t.quota]
    t["g"] = t.group.map(GROUPS.index); t["q"] = t.season.map(SEASONS.index)
    for r in t.sort_values(["g", "records"], ascending=[True, False]).itertuples():
        if r.scientific_name not in idx:
            idx[r.scientific_name] = len(names); names.append([r.species, r.scientific_name, r.g])
        out.setdefault(r.id, [[], [], [], []])[r.q].append([idx[r.scientific_name], int(r.records)])
    return names, out


def points():
    def merge(df, gap, better=lambda r: 0):
        keep = []
        for r in sorted(df.to_dict("records"), key=better):
            if not any(meters(r["lon"], r["lat"], k["lon"], k["lat"]) < gap for k in keep): keep.append(r)
        return keep
    xy = lambda r: [round(r["lon"], 5), round(r["lat"], 5)]
    b = rd("transport/bus_stops.csv"); bus = []
    for n, g in b.groupby("name"):
        grp = []
        for r in g.to_dict("records"):
            rs = set(s(r["routes"]).split("、")); inter = "公路客運" in r["kinds"]
            hit = next((k for k in grp if meters(r["lon"], r["lat"], k[1], k[2]) < 150), None)
            eta = s(r["eta_snapshot"])
            if hit: hit[3] |= rs; hit[4] |= inter; hit[5] = "；".join(filter(None, [hit[5], eta]))
            else: grp.append([n, *xy(r), rs, inter, eta])
        bus += grp
    bus = [[n, x, y, "、".join(sorted(rs - {""}, key=lambda v: (len(v), v))), int(it), "；".join(sorted(set(e.split("；")) - {""}, key=lambda v: (int(v.split()[-2]), v))[:3])] for n, x, y, rs, it, e in bus]
    y = rd("transport/youbike.csv"); bike = [[s(r["name"]).replace("YouBike2.0_", ""), *xy(r), i(r["capacity"]), i(r["available_rent"]), i(r["available_return"])] for r in y.to_dict("records")]
    c = rd("transport/parking_city.csv").assign(src="市府"); t = rd("transport/parking_tdx.csv").assign(src="TDX")
    off = merge(pd.concat([c, t], ignore_index=True), 80, lambda r: (pd.isna(r["total_spaces"]), r["src"] != "市府"))
    o = rd("facilities/osm_facilities.csv")
    op = [r for r in o[o.type == "停車場"].to_dict("records") if not any(meters(r["lon"], r["lat"], k["lon"], k["lat"]) < 80 for k in off)]
    park = [[s(r["name"]), *xy(r), i(r["total_spaces"]) if pd.notna(r["total_spaces"]) and r["total_spaces"] > 0 else None, s(r["fee"], 60), r["src"], i(r["available_spaces"])] for r in off]
    park += [[s(r["name"]) or "停車場（未命名）", *xy(r), None, {"yes": "收費", "no": "免費"}.get(s(r["fee"]), ""), "OSM", None] for r in op]
    h = rd("facilities/hotels.csv"); hotel = [[s(r["name"]), *xy(r), s(r["tel"])] for r in h.to_dict("records")]
    food = [[s(r["name"]), *xy(r), int(r["type"] == "咖啡廳")] for r in o[o.type.isin(["餐廳", "咖啡廳"]) & o.name.notna()].to_dict("records")]
    wc = [xy(r) for r in merge(o[o.type == "廁所"], 30)]
    shop = [[s(r["name"]) or "超商", *xy(r)] for r in o[o.type == "超商"].to_dict("records")]
    return {"bus": bus, "bike": bike, "park": park, "hotel": hotel, "food": food, "wc": wc, "shop": shop}


def instagram(a):
    d = rd("social/ig_posts_by_attraction.csv"); un = rd("social/ig_unmatched.csv"); out = {}
    skip = d[[(k, p) in IG_EXCLUDE for k, p in zip(d.attraction_id, d.post_id)]]
    d = d.drop(skip.index)
    for r in d.sort_values(["n_places_in_post", "likes"], ascending=[True, False]).itertuples():
        out.setdefault(r.attraction_id, []).append([r.url, r.date, i(r.likes), int(r.n_places_in_post)])
    f = RAW / "extra_attractions.csv"
    if f.exists():
        e = pd.read_csv(f); allp = pd.concat([rd("social/ig_posts_by_attraction.csv"), un]).drop_duplicates("post_id")
        for k, row in enumerate(e.itertuples()):
            if pd.isna(row.lon): continue
            txt = allp.location_name.fillna("") + allp.get("caption_start", pd.Series("", index=allp.index)).fillna("")
            hit = allp[txt.str.contains(re.escape(row.ig_keyword)) | allp.post_id.isin(skip.post_id)]
            out[f"X{k + 1}"] = [[r.url, r.date, i(r.likes), 1] for r in hit.itertuples()]
    return out


def build_attractions():
    if not (RAW / "attractions_summary.csv").exists():
        print("  attractions.js: 找不到 data/raw/attractions/，略過"); return
    a = load_attractions(); meta = json.loads((RAW / "meta.json").read_text(encoding="utf-8"))
    g = lambda r, c: i(r[c]) if c in r and pd.notna(r[c]) else None
    rows = [[r["id"], r["name"], r["district"], round(r["lon"], 5), round(r["lat"], 5), s(r["address"]), s(r["tel"]), s(r["themes"]),
             max(STAY.get(t, 40) for t in s(r["themes"]).split("、")), g(r, "flickr_photographers"), g(r, "bio_species"),
             s(r.get("nearest_rail")), None if pd.isna(r.get("nearest_rail_km")) else round(float(r["nearest_rail_km"]), 1)] for r in a.to_dict("records")]
    hot, uniq = hot_clusters(a, city_photos())
    for r in rows: r[9] = uniq[r[0]]
    bio_points()
    names, sp = species(a)
    obj = {"collected": pd.to_datetime(meta["collected_at_utc"], utc=True).tz_convert("Asia/Taipei").strftime("%Y/%m/%d"), "rows": rows, "hot": hot,
           "snap": pd.to_datetime(rd("transport/youbike.csv").collected_at_utc.iloc[0], utc=True).tz_convert("Asia/Taipei").strftime("%m/%d %H:%M"), "photos": photos(a), "sp": names, "bio": sp, "groups": GROUPS, "ig": instagram(a), "pt": points()}
    text = json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    OUT.write_text(f"window.__TAOYUN_ATTR={text};\n", encoding="utf-8")
    print(f"  attractions.js: {len(text.encode()) / 1e3:,.0f} KB，{len(rows)} 個景點、{len(obj['photos'])} 個有照片")


if __name__ == "__main__":
    build_attractions()
