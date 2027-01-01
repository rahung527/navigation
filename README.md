# 網頁導航

台灣地圖導航網頁原型：https://rahung527.github.io/navigation/

- 地圖、搜尋、號誌與速限：© OpenStreetMap 貢獻者（ODbL）
- `road/`：全台紅綠燈、斑馬線、速限、隧道，取自 [Overture Maps](https://overturemaps.org/) 2026-12-16.0，原始資料 © OpenStreetMap 貢獻者（ODbL）
- `road/` 內的車道數與禁行機車路段：取自 [Layercake](https://layercake.openstreetmap.us/)（OpenStreetMap US）2026-12-30，原始資料 © OpenStreetMap 貢獻者（ODbL）
- 路線：FOSSGIS 的公用 OSRM 與 Valhalla 服務
- `poi/`：加油站、超商、停車場、廁所、充電站，取自 Overture Maps 2026-12-16.0 的 places（CDLA Permissive 2.0 等，見 [Overture 授權說明](https://docs.overturemaps.org/attribution/)）與 OpenStreetMap（ODbL）
- `addr/`：門牌座標，取自 Overture Maps 2026-12-16.0 的 addresses，原始資料為 OpenAddresses 彙整的各縣市政府開放資料（CC BY 4.0，見 [Overture 授權說明](https://docs.overturemaps.org/attribution/)）；已重新整理成依路名分檔的格式。宜蘭縣、南投縣、嘉義市、連江縣不在這份資料內
- `place/`：車站、地標與店家名稱索引。車站、學校、醫院、機場等取自 © OpenStreetMap 貢獻者（ODbL），店家與其他地點取自 Overture Maps 2026-12-16.0 的 places（CDLA Permissive 2.0 等，見 Overture 授權說明），已去除重複與位置明顯有誤的項目
- `cameras.json`：測速、闖紅燈與科技執法地點來自內政部警政署及各縣市警察局等機關的開放資料，依[政府資料開放授權條款](https://data.gov.tw/license)使用；平交道與部分座標 © OpenStreetMap 貢獻者（ODbL）。整理自 [tw-speed-cameras](https://github.com/HansChen00021/tw-speed-cameras)，資料日期 2027-01-01，位置與速限以現場標誌為準。已排除該專案註明不得再利用的民間網站、Google 地圖座標等來源。
- `freeway.json`、`minor/`：國道與台61線上的定位點，以及窄巷、偏僻小路、產業道路的位置，取自 Overture Maps 2026-12-16.0 與 Layercake，原始資料 © OpenStreetMap 貢獻者（ODbL）。窄路是依道路等級、路寬與名稱推估，不保證完整
- `bld/`：建物輪廓，取自 Overture Maps 2026-12-16.0 的 buildings，原始資料為 © OpenStreetMap 貢獻者（ODbL）與 Shi 等人的東亞建物資料集（[zenodo 8174931](https://zenodo.org/records/8174931)，CC BY 4.0）；已簡化輪廓並略去 45 平方公尺以下的建物。多數建物沒有高度資料，高度為推估值
- 天氣：中央氣象署氣象資料開放平臺（O-A0003-001 測站觀測、O-A0002-001 雨量、F-D0047-093 鄉鎮天氣預報），依[政府資料開放授權條款](https://data.gov.tw/license)使用，網頁直接讀取官方公開的 [AWS 存放區](https://registry.opendata.aws/cwa_opendata)，不送出使用者位置。

## 使用說明與免責

這是個人製作的免費試用網頁，不是政府或任何地圖公司的官方服務，也沒有獲得它們背書。路線、速限、測速、紅綠燈與路況可能有誤或過時，上路請以現場標誌、號誌和交通法規為準。規劃路線和搜尋時，位置與搜尋文字會傳給上列公用服務；本網頁不儲存使用者的位置。

本儲存庫內取自 OpenStreetMap 的衍生資料（`road/`、`minor/`、`freeway.json`、`bld/` 等）依 [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/) 提供。
