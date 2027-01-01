# 網頁導航

台灣地圖導航網頁原型：https://rahung527.github.io/navigation/

- 正式版是 `index.html`，測試版是 `beta.html`。新功能先改 `beta.html` 與 `version.json` 的 `beta`；站長說「發布」後，才把 `beta.html` 複製成 `index.html` 並更新 `live`
- 地圖、搜尋、號誌與速限：© OpenStreetMap 貢獻者（ODbL）
- `road/`：全台紅綠燈、斑馬線、速限、隧道，取自 [Overture Maps](https://overturemaps.org/) 2026-12-16.0，原始資料 © OpenStreetMap 貢獻者（ODbL）
- `road/` 內的車道數與禁行機車路段：取自 [Layercake](https://layercake.openstreetmap.us/)（OpenStreetMap US）2026-12-30，原始資料 © OpenStreetMap 貢獻者（ODbL）
- `road/` 內的國道、匝道、快速道路與橋梁範圍（`g`）和設在這些道路上的號誌（`f`）：由上述 Overture 與 Layercake 資料整理，用來排除橋下平面道路的號誌
- 路線：FOSSGIS 的公用 OSRM 與 Valhalla 服務
- `poi/`：加油站、超商、停車場、廁所、充電站，取自 Overture Maps 2026-12-16.0 的 places（CDLA Permissive 2.0 等，見 [Overture 授權說明](https://docs.overturemaps.org/attribution/)）與 OpenStreetMap（ODbL）
- `addr/`：門牌座標，取自 Overture Maps 2026-12-16.0 的 addresses，原始資料為 OpenAddresses 彙整的各縣市政府開放資料（CC BY 4.0，見 [Overture 授權說明](https://docs.overturemaps.org/attribution/)）；已重新整理成依路名分檔的格式。宜蘭縣、南投縣、嘉義市、連江縣不在這份資料內
- `place/`：車站、地標與店家名稱索引。車站、學校、醫院、機場等取自 © OpenStreetMap 貢獻者（ODbL），店家與其他地點取自 Overture Maps 2026-12-16.0 的 places（CDLA Permissive 2.0 等，見 Overture 授權說明），已去除重複與位置明顯有誤的項目
- `cameras.json`：測速、闖紅燈與科技執法地點來自內政部警政署及各縣市警察局等機關的開放資料，依[政府資料開放授權條款](https://data.gov.tw/license)使用；平交道與部分座標 © OpenStreetMap 貢獻者（ODbL）。整理自 [tw-speed-cameras](https://github.com/HansChen00021/tw-speed-cameras)，資料日期 2027-01-01，位置與速限以現場標誌為準。已排除該專案註明不得再利用的民間網站、Google 地圖座標等來源。
- `freeway.json`、`minor/`：國道與台61線上的定位點，以及窄巷、偏僻小路、產業道路的位置，取自 Overture Maps 2026-12-16.0 與 Layercake，原始資料 © OpenStreetMap 貢獻者（ODbL）。窄路是依道路等級、路寬與名稱推估，不保證完整
- 停車場收費（`open-data` 分支的 `parking.json`，每天由 `tools/parking.py` 整理）：臺北市停車場資訊、新北市路外公共停車場資訊、桃園市路外停車資訊，依[政府資料開放授權條款](https://data.gov.tw/license)使用；收費與類型由公告文字判讀。其他縣市在使用者有 TDX 金鑰時由 TDX 補充
- 充電站與公廁（`open-data` 分支的 `charge.json`、`wc.json`，由 `tools/places.py` 整理）：桃園市電動車充電站、臺北市營利型電動車充換電站、環境部全國公廁建檔資料，依[政府資料開放授權條款](https://data.gov.tw/license)使用；臺北市資料沒有座標，用 `addr/` 的門牌換算
- 附近的照片：使用者同意後才查詢 [Panoramax](https://api.panoramax.xyz/)（台灣的照片在 panoramax.osm.tw，多為 CC BY-SA 4.0）與[維基共享資源](https://commons.wikimedia.org/)，只顯示連結來的照片，不另外存檔，作者與授權寫在每張照片下方
- `bld/`：建物輪廓，取自 Overture Maps 2026-12-16.0 的 buildings，原始資料為 © OpenStreetMap 貢獻者（ODbL）與 Shi 等人的東亞建物資料集（[zenodo 8174931](https://zenodo.org/records/8174931)，CC BY 4.0）；已簡化輪廓並略去 45 平方公尺以下的建物。多數建物沒有高度資料，高度為推估值
- 天氣：中央氣象署氣象資料開放平臺（O-A0003-001 測站觀測、O-A0002-001 雨量、F-D0047-093 鄉鎮天氣預報），依[政府資料開放授權條款](https://data.gov.tw/license)使用，網頁直接讀取官方公開的 [AWS 存放區](https://registry.opendata.aws/cwa_opendata)，不送出使用者位置。
- `shop/`：店家電話與地址，取自 Overture Maps 2026-12-16.0 的 places（授權見 Overture 說明）。Google 評價不在本站顯示，只提供前往 Google 地圖的連結。
- 紅綠燈時制：臺北市政府交通局「路口號誌時制計畫」（[145720](https://data.gov.tw/dataset/145720)）；平交道列車推估：國營臺灣鐵路公司時刻表（[6138](https://data.gov.tw/dataset/6138)）與車站基本資料（[33425](https://data.gov.tw/dataset/33425)），皆依[政府資料開放授權條款第1版](https://data.gov.tw/license)。由 `.github/workflows/open-data.yml` 每天下載，經 `tools/open_data.py` 整理後放在 `open-data` 分支。秒數與通過時間都是推估，以現場號誌與警示為準。
- `share/`：多人共用回報的 Cloudflare 程式，說明見 [share/README.md](share/README.md)。

## 使用說明與免責

這是個人製作的免費試用網頁，不是政府或任何地圖公司的官方服務，也沒有獲得它們背書。路線、速限、測速、紅綠燈與路況可能有誤或過時，上路請以現場標誌、號誌和交通法規為準。規劃路線和搜尋時，位置與搜尋文字會傳給上列公用服務；本網頁不儲存使用者的位置。

本儲存庫內取自 OpenStreetMap 的衍生資料（`road/`、`minor/`、`freeway.json`、`bld/` 等）依 [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/) 提供。
