# 桃運通｜整合即時運輸、歷史圖資與生態觀察的桃園觀光 WebGIS

網際網路地理資訊系統期末專題。涵蓋桃園 13 個行政區、341 個官方景點；機場周邊另以等時圈做細部分析。整合 Flickr 拍照熱度、即時交通、百年歷史地圖、生物目擊與景點資料，做成一個可在瀏覽器操作的 Leaflet 網站。

- 組長：吳星怡
- 組員：黃姸儒、邱昱晴、陳美妮

## 快速開始

**直接看網站**：用瀏覽器打開 `docs/index.html`（需要連網載入 Leaflet 與底圖圖磚）。只要一個檔案的話，用 `dist/taoyun_standalone.html`，資料已內嵌。

**發布成網址（GitHub Pages）**：repo → Settings → Pages → Source 選 `Deploy from a branch`，Branch 選 `main`、資料夾選 `/docs` → Save。幾分鐘後網址會出現在同一頁。

## 網站功能與計畫書對照

| 計畫書功能 | 網站區塊 | 狀態 |
|---|---|---|
| 官方景點與私房景點（Flickr 密度分析） | 熱度地圖、熱點排行、每年分布 | 完成：攝影者密度熱度圖、前十熱點、2022–2026 逐年比較 |
| 全桃園景點 | 全桃園景點 | 完成：341 個景點的拍照熱度、物種數、公車路線；每個景點可查公車、YouBike、停車、餐飲、廁所、旅宿、照片、當季物種與 IG 貼文 |
| 即時交通查詢 | 熱度地圖「即時交通」、熱點周邊、等時圈內交通站點 | 部分：2026/11/17 15:49 快照；網站上線後需後端定時更新 |
| 路徑規劃 | 行程提案、全桃園景點 | 部分：等時圈用 openrouteservice 預先計算，開車／機車／單車路線用 Valhalla；大眾運輸轉乘規劃待建置（建議 OpenTripPlanner，班表資料已備齊） |
| 行程提案 | 行程提案 | 完成：依出發地、時間、交通方式、主題、範圍排行程；可保留、替換、移除、排序、加入景點。開車／機車／單車用 Valhalla 實際路網時間，公車為粗估 |
| 歷史狀況分析（車位時段熱度） | － | 收集程式已備（`collector/`＋GitHub Actions），需累積數週資料 |
| 歷史時光機 | 歷史時光機 | 完成：68 個中研院歷史圖層，透明度／左右拉桿比對 |
| 舊照片定位 | 歷史時光機右側：走讀各站照片、舊街區老照片 | 完成：Commons＋國家文化記憶庫，依年代瀏覽 |
| 線上／線下結合 | 走讀路線草稿 | 草稿：沿 OSM 步行路網自動串接 6 站（第 5 站為誤判，需人工調整） |
| 生物目擊地圖 | 生物目擊 | 完成：10,151 筆 iNaturalist＋TBIA，依類別與季節篩選 |
| 景點與住宿查詢 | 熱點周邊（停車場、旅館） | 完成：市府旅宿資料、停車場總車位 |

## 專案結構

```
taoyun-webgis/
├── docs/                      網站（GitHub Pages 從這裡發布）
│   ├── index.html             主頁面：Leaflet 地圖與所有互動
│   └── data/                  網站資料（由 scripts/build_data.py 產生）
│       ├── heatmap.js         Flickr 照片點、等時圈、旅館、生物目擊
│       ├── ext.js             即時交通快照、歷史圖層、景點池、走讀路線
│       ├── photos.js          照片圖冊、走讀各站照片、老照片
│       ├── stations.js        等時圈內的 YouBike／公車／機捷站
│       ├── isochrones.js      前 10 名等時圈與已完成清單（openrouteservice）
│       ├── iso/               其餘景點的等時圈，點到才載入
│       └── attractions.js     全桃園 341 個景點與周邊資料
├── dist/
│   └── taoyun_standalone.html 資料內嵌的單一檔案版（離線分享用）
├── data/
│   ├── raw/                   各 notebook 抓下來的原始資料（見下表）
│   └── snapshots/             collector 累積的車位快照
├── notebooks/                 抓資料的 Colab（依編號執行）
├── scripts/
│   ├── build_data.py          data/raw → docs/data
│   ├── build_attractions.py  data/raw/attractions → docs/data/attractions.js（build_data.py 會呼叫）
│   └── build_standalone.py    docs → dist/taoyun_standalone.html（單檔版）
├── collector/
│   └── collect.py             定時抓停車場與 YouBike 車位
├── .github/workflows/
│   └── collect.yml            GitHub Actions 排程（預設只能手動執行）
├── proposal/                  期末專題計畫書、附錄資料產製履歷
└── requirements.txt
```

## 資料與抓取程式

| 資料夾 | 內容 | 產生方式 | 擷取日期 |
|---|---|---|---|
| `data/raw/taoyuan_airport_isochrones.geojson` | 機場步行 30／60 分、開車 10／15／30 分等時圈 | openrouteservice（組內先前處理） | 2026/11 |
| `data/raw/flickr/`（**不進 repo**） | 開車 15 分鐘內的 Flickr 地理標記照片 15,082 張（2022/1–2026/11） | Flickr API（組內先前處理，流程同 `00` notebook 第 5 節） | 2026/11 |
| `data/raw/heatmap_extra/` | 前五熱點周邊旅館 | `01_heatmap_extra_data.ipynb` | 2026/11/17 |
| `data/raw/biodiversity/` | iNaturalist 研究等級 7,904 筆、TBIA 2,247 筆 | `02_biodiversity.ipynb` | 2026/11/17 |
| `data/raw/extended/A_realtime/` | 公車到站、YouBike、停車場快照 | `03` A | 2026/11/17 15:49 |
| `data/raw/extended/B_history/` | 車位收集的 GitHub Actions 範本 | `03` B | － |
| `data/raw/extended/C_routing/` | 公車路線／站序／班表／線形、機捷車站／時刻、YouBike 站 | `03` C（OSM 路網太大未收錄） | 2026/11/17 |
| `data/raw/extended/D_itinerary/` | 主題景點池 436 筆 | `03` D | 2026/11/17 |
| `data/raw/extended/E_timemachine/` | 中研院、國土測繪中心 WMTS 圖層清單 | `03` E | 2026/11/17 |
| `data/raw/extended/G_walk/` | 走讀路線草稿 | `03` G | 2026/11/17 |
| `data/raw/extended/H_photos/` | Flickr 圖冊照片、Commons 與國家文化記憶庫照片 | `04_photos.ipynb` | 2026/11/17 |

`data/raw/attractions/` 是 `05_attractions_all.ipynb` 的輸出（2026/12/19，全市 341 個景點）。其中 Flickr 逐張點位、含 All Rights Reserved 的完整圖冊、iNaturalist／TBIA 逐筆點位不進 repo（見 `.gitignore`）；網站只用整理後的結果。

要補官方清單沒有的景點，在 `data/raw/attractions/extra_attractions.csv` 填名稱與經緯度，再重建網站資料。目前「後湖溪逐浪天梯」等待填座標。

### Notebook 執行順序

| Notebook | 用途 | 金鑰 |
|---|---|---|
| `00_Taoyuan_WebGIS_Colab_original.ipynb` | 原始全市資料蒐集流程 | TDX、Flickr |
| `01_heatmap_extra_data.ipynb` | 熱點周邊停車場、旅館、照片 | Flickr（TDX 可選） |
| `02_biodiversity.ipynb` | 生物目擊 | 不用 |
| `03_transport_history.ipynb` | 運輸整合與地方歷史（A–G） | TDX |
| `04_photos.ipynb` | 照片圖冊、走讀照片、老照片 | Flickr |
| `05_attractions_all.ipynb` | 全市 341 個景點的交通、設施、生物、照片、IG | TDX、Flickr |
| `06_isochrones_ors.ipynb` | 341 個景點的等時圈 | openrouteservice（`ORS_API_KEY`） |

金鑰一律放 Colab 左側「金鑰」（`TDX_CLIENT_ID`、`TDX_CLIENT_SECRET`、`FLICKR_API_KEY`），不要寫進程式或 commit。

### 更新網站資料

1. 跑對應的 notebook，把下載的 ZIP 解壓到 `data/raw/` 相同位置。
2. 重建網站資料：
   ```bash
   pip install -r requirements.txt
   python scripts/build_data.py
   python scripts/build_standalone.py
   ```
3. commit `docs/data/`、`dist/` 並 push，GitHub Pages 會自動更新。

### Flickr 原始資料（不進 repo）

`data/raw/flickr/*.csv` 每列含攝影者帳號、照片 ID、拍攝時間與座標，屬第三方帳號的個人足跡，且 Flickr API 條款限制大量轉存，所以列在 `.gitignore`，不公開。網站用的 `docs/data/heatmap.js` 已去識別化：

- 攝影者帳號換成流水號（只用來計算「幾位攝影者」），不含帳號本身；
- 照片 ID 只保留圖冊用到的 14 張 CC 照片，其餘為 0。

需要重建熱度圖時，用 `00_Taoyuan_WebGIS_Colab_original.ipynb` 第 5 節搭配自己的 `FLICKR_API_KEY` 重抓，存成 `data/raw/flickr/flickr_airport_drive15_2022_2026.csv`（欄位 `photo_id,taken,lon,lat,url`），再跑 `build_data.py`。檔案不存在時，`build_data.py` 會沿用現有的 `heatmap.js`。

## 開啟車位歷史收集（歷史狀況分析）

1. Settings → Secrets and variables → Actions：新增 `TDX_CLIENT_ID`、`TDX_CLIENT_SECRET`。
2. Settings → Actions → General → Workflow permissions：選「Read and write permissions」。
3. Actions 分頁 → `collect-availability` → Run workflow，確認能成功寫入 `data/snapshots/`。
4. 打開 `.github/workflows/collect.yml` 裡 `schedule` 的註解並 push，之後每 15 分鐘自動累積。

每 15 分鐘一筆，一天約 2 MB；累積數週後即可做「星期 × 時段」的剩餘車位熱度。

## 已知限制

- **TDX 觀光 API**：2026/11 測試時景點、餐廳、活動三種路徑皆回 404，景點改用桃園市政府開放資料。
- **國家文化記憶庫**：開放資料集只有 `subject=other` 有回應，其他主題代碼皆回 HTTP 500；OpenAPI 需申請金鑰並綁定固定 IP。
- **Wikimedia Commons**：雲端主機易被限流（HTTP 429），需在 User-Agent 附聯絡方式並放慢請求。
- **即時交通**是單次快照；正式上線需後端（如 FastAPI）定時向 TDX 更新。
- **景點主題**以關鍵字自動判斷，有誤判（例：商圈被標為歷史）；走讀路線第 5 站「福昇商旅」為旅館誤判。
- **等時圈**：用 `notebooks/06_isochrones_ors.ipynb` 向 openrouteservice 預先計算，網頁只讀檔案，所以不需要後端，金鑰也不會公開。還沒算好的景點暫時由 Valhalla 公用伺服器即時計算，頁面會標示來源；兩者演算法不同，範圍會略有差異。
- **行程路線**：由瀏覽器呼叫 FOSSGIS 的 Valhalla 公用伺服器（合理使用限制，已限制每 1.1 秒一次並快取），連不上時改用直線距離估算。時間不含塞車。
- **行程沒有營業時間資料**，公車段為粗估。
- **等時圈內站點**：開車 30 分鐘範圍延伸到新北，但只收錄桃園市的公車與 YouBike；新北段只有機捷站。
- **全桃園景點**：距離為直線距離，且每個景點只有一個座標，步道、公路等長條形景點只代表那一點附近。桃園機場的 Flickr 照片超過抓取上限，只含 2025 年 4 月以後，人數偏低。TBIA 2024 年 12 月與 2025 年 4 月達筆數上限，物種數可能略低。物種數受觀察者常去地點影響。
- **照片授權**：圖冊 40 張 Flickr 照片中 26 張為 All Rights Reserved，網站不顯示這些圖片，只列出 Flickr 原頁連結；顯示的 14 張皆為 CC 授權並標註作者與授權。每個熱點只剩 2–4 張可看。

## 資料來源與授權

- Flickr：照片版權屬各攝影者，依各照片授權標示。
- 交通部 TDX 運輸資料流通服務平臺：政府資料開放授權條款。
- 桃園市政府資料開放平台：政府資料開放授權條款。
- 中央研究院人文社會科學研究中心 GIS 專題中心：桃園百年歷史地圖、臺灣百年歷史地圖 WMTS。
- 內政部國土測繪中心：臺灣通用電子地圖、正射影像 WMTS。
- OpenStreetMap contributors：ODbL。
- iNaturalist、TBIA 生物多樣性資料庫共通查詢系統：依各筆紀錄授權。
- Wikimedia Commons、國家文化記憶庫：依各筆素材授權（頁面上逐張標示）。
- openrouteservice：等時圈計算。

程式碼授權尚未指定；如需開源，請在 repo 根目錄加入 `LICENSE`（例如 MIT）。資料檔不適用程式碼授權，請依上列各來源條款使用。
