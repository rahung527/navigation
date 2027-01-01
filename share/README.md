# 導航地圖：共用回報

讓同一個網頁的使用者看到彼此回報的紅綠燈變換時間與事故。跑在 Cloudflare Workers 免費版，資料放在 D1。

[![安裝到 Cloudflare](https://deploy.workers.cloudflare.com/button)](https://deploy.workers.cloudflare.com/?url=https://github.com/rahung527/navigation/tree/main/share)

- 收到的內容：路口位置、方向、燈色、時間，或事件種類與地點，加上一組瀏覽器隨機產生的代碼。程式不存 IP、姓名、起訖點與行車軌跡。
- 回報問題：使用者寫的內容、類別、網頁版本、手機種類，勾選時加座標。只有持有站長代碼的人能讀取與刪除，最多保留 180 天；程式只存代碼的雜湊值。
- 自動消失：事故與故障車 45 分鐘、壅塞 30 分鐘、積水 2 小時、封路 4 小時、施工 12 小時；按「還在」會延長，但有上限。回報者一次或其他兩個人按「已排除」就消失。
- 每天 03:30（台灣時間）刪除過期一天的事件與滿 30 天的紅綠燈紀錄。
- 測試：`node --test`（Node 24 以上，使用模擬資料庫）。
