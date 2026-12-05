# 每日獎勵 DOM 調查（2026-12-05，只讀）

用 Chrome 瀏覽器工具在新分頁調查。**沒有按 Claim、👍、Post／Publish，沒有送出任何請求。** 唯一互動：dashboard 切 Blue（檢視切換）、`/generate` 勾選一次「全選」框後立刻取消（本機 UI 狀態）。

## 1. Buzz Dashboard `/user/buzz-dashboard`

- 預設 **Yellow**，網址不變（切換不改 URL）。
- 分頁是 Mantine SegmentedControl：`label.mantine-SegmentedControl-label`，文字 `Blue`／`Green`／`Yellow`；每個 label 旁有 `input[type=radio]`（value 小寫，如 `blue`）。
  - 選取狀態：label 屬性 `data-active="true"` 且其 `input.checked === true`（Yellow 預設選取時 `aria-selected="true"`，切到 Blue 後改為 `data-active`；**判斷以 `input.checked` 為準**）。
  - 切換方式：點 Blue 的 label（`find` 得到可點的 generic「Blue」）。
- 同頁另有時間範圍 SegmentedControl（24h／7d／Weekly／12m）與 Compensation／Tips，文字不可與 Blue／Green／Yellow 混淆；比對時限定 label 文字完全等於 `Blue`。
- 「Ways to earn Blue Buzz」每列是 `div.rewardCard`（class 含 `rewardCard`；完成者另有 `rewardCardCompleted`），列名在 `p.mantine-Text-root`，列內文字形如 `25By claiming it daily in the Image generator0 / 250%`：點數、列名、`x / y`、百分比相連。解析用 `(\d+)\s*\/\s*(\d+)`。
- 今日實測（Blue）：
  - `For each unique reaction you give` 0/100
  - `For feedback given on the generator` 0/40（每次 4 點 → 10 次）
  - `For first 3 people that you follow each day` 0/30
  - `By claiming it daily in the Image generator` **0/25**
  - `For the first image post you make each day` **25/25**（rewardCardCompleted，使用者先前手動發過）
- 備案：頁面有可能走 tRPC 讀 Blue 進度，但未觀察到請求；本計畫採 DOM 解析。

## 2. `/generate`

- **Claim 按鈕**：`button`，文字 `Claim 25 Buzz`（數字隨會員），`data-variant="outline"`、`data-size="compact-xs"`。實測唯一且可見；比對用 `/^Claim\s+\d+\s+Buzz$/i`。今日 dashboard claim 為 0/25 且按鈕存在，與預期一致。**未點擊。**
- **👍**：`button[aria-label="Like"]`（另有 `Dislike`、`Favorite`、`Improve`、`Download`，勿混淆；`Favorite` 是愛心）。
  - 已按：`aria-pressed="true"`、`data-variant="light"`（綠底）；未按：`aria-pressed="false"`、`data-variant="subtle"`。**以 `aria-pressed` 為準。**
  - 實測佇列載入 8 張可見（列表會隨捲動載入更多）；其中 1 張已按（使用者手動按過的第 3 張）。
  - 👍 對應的 tRPC 方法與輸入形狀**未觀察到**（需點擊才會發出請求，本調查不點）。Task 5 的處理：不猜方法名；點擊後以 `aria-pressed` 變 `true` ＋ 該次 POST 回應 ok 作為成功判斷，並記錄被觀察到的 POST 路徑到 log；最終以 dashboard `For feedback given` 進度增加核對。
- **選圖與 Post**：每張圖左上有 `input[type=checkbox].mantine-Checkbox-input`（無 aria-label）；工具列最前面的 checkbox 是「Select all」（勾選後顯示 `66 selected`）。勾選任一張後，工具列出現 `button` 文字 `Post`（class 含 `buttonPos`）。取消勾選後 Post 按鈕消失。**未點 Post。**
  - 隨機選一張：用「圖片卡片內的 checkbox」（排除工具列的全選框）。需在實作時以「位於含 `<img>` 的卡片內」判斷，避免誤點全選（會選 66 張）。

## 3. Post 編輯頁（僅依使用者截圖，**未實測**）

- 從 generator 勾選圖片按 Post 後進入貼文編輯頁；有 `Publish`、`Save as Draft`、`Import from Generator`、`Delete Post`。
- `Publish` 在圖片 loading 時為灰色不可按（截圖 #6），完成後變藍可按（截圖 #7），約需 2 分鐘。
- 網址形式、`Publish` 的 disabled 判斷（屬性或 class）、發布後導向——**留給首次真實執行**；實作用「按鈕文字 `Publish`、可見、`disabled` 為 false」為準，並在逾時時於 log 記錄該按鈕的屬性供除錯。

## 4. 無法只讀確認、留給首次真實執行

1. 👍 的 tRPC 方法名／輸入形狀。
2. Claim 點擊後的請求與按鈕消失行為。
3. Post 編輯頁網址、Publish 的 disabled 判斷、發布成功後的導向／回應。
4. 👍 列表捲動載入更多圖的行為（目前只確認初始 8 張可見）。

## 5. 對計畫的影響（rulings）

- Dashboard Blue 判斷：`input.checked`；切換：點 Blue 的 label，點完輪詢確認。
- Task 5 不鎖定 mutation 名稱，改以 `aria-pressed` 狀態轉換＋回應 ok 驗證；仍保留「只能點 `aria-label="Like"`、跳過 `aria-pressed="true"`、不碰 Favorite／Dislike」。
- Task 6 以 generator 頁「勾圖 → Post → 編輯頁等 Publish」為流程，而非 `Import from Generator`；若 Post 按鈕開出的不是編輯頁，logged 失敗並不重試。
