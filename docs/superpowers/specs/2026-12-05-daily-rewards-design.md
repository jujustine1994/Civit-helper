# 每日獎勵擴充設計（2026-12-05）

## 目的

在現有「50 愛心＋3 追蹤」之外，讓使用者勾選是否也自動領取 Civitai 其他每日 Blue Buzz 獎勵。目的是省下每天手動點的時間；使用者會員等級不同，獎勵數字不固定。

## 範圍

五個可勾選項目（GUI 設定，各自獨立）：

| 項目 | 說明 | Dashboard 對應列 |
|---|---|---|
| 愛心 50 | 現有功能，不改行為 | For each unique reaction you give（0/100） |
| 追蹤 3 | 現有功能，不改行為 | For first 3 people that you follow（0/30） |
| Claim Buzz | `/generate` 左下 `Claim N Buzz` 按鈕，N 依會員而異 | By claiming it daily（0/25） |
| 👍 十張 | `/generate` 佇列中自己生成圖片的 👍（feedback），最多 10 張 | For feedback given on the generator（0/40） |
| 發 Post | 隨機挑 generator 一張圖，Import from Generator 後 Publish，每日首篇 | For the first image post（0/25） |

## 非目標／反目標

- 不改變現有愛心／追蹤的選取、去重、意圖寫入與確認邏輯。
- 不因新任務失敗而改變主任務的 result／進度。
- 不跳過帳號綁定、日期與 20 分鐘上限等既有防護；不盲目重按 toggle。
- 不自動開新的排程時間；新任務跟隨現有 04:00／手動入口。

## 決定（使用者已確認）

1. 五項皆為 GUI 勾選框。**新三項預設不勾**；愛心與追蹤預設維持勾選（等同現狀），也可取消。設定存在 `state.db` 的 `metadata`（key `settings`），不新增設定檔。
2. 執行順序：愛心／追蹤 → Claim Buzz → 👍 → Post（Post 最久，放最後）。各項獨立 try，失敗只記錄。
3. Post 選 A：從 generator 隨機挑可發的圖，全自動，不需使用者預覽。Publish 在 loading 完成前不可按；等候約 2 分鐘（以 Publish 變可按為準，上限約 5 分鐘），不重試點擊。
4. **警告**（兩種情況同樣處理）：(a) generator 沒有可發布的圖；(b) 可按 👍 的圖不足 10 張。處理：寫入執行紀錄一行含「請去生成圖片」，並在 GUI 主視窗顯示紅字橫幅，保留到下次執行時條件已解除為止。不靠彈窗（04:00 使用者不在場）。
5. 成功判斷以 Buzz Dashboard「Ways to earn」進度為準：項目開始前讀一次（已滿則跳過）、完成後再讀一次（進度增加才算成功）。讀不到 dashboard 時退回既有「意圖＋成功回應＋重新讀取」機制，並在紀錄註明未能以 dashboard 核對。
6. Claim Buzz 看不到按鈕：若 dashboard 顯示 claim 為 0/N → 記錄「應可領取但找不到按鈕」；若已滿 → 靜默跳過。不重複點擊。

## 約束與已知風險

- Dashboard 預設顯示 Yellow 分頁、網址相同；必須先切到 **Blue** 分頁才讀得到 Blue 的任務進度。切換方式（點分頁標籤，或直接呼叫該頁使用的 tRPC 讀取接口）待 DOM／網路調查後決定；切換失敗即視為讀不到，走決定 5 的退回路徑。
- 非 Blue 的 Buzz 種類（Yellow／Green）不在範圍內。
- 👍 與愛心是不同反應；👍 已按下的須識別並跳過，不可取消。
- Post 為公開發布；成人內容風險由使用者承擔（已選 A）。
- 所有調查先只讀：不點、不發文、不送反應；不記錄 cookie／token。
- 修改 `extension/page_source.mjs` 後須 `npm.cmd run build` 產生 `page.mjs`，並升版本號、請使用者在 `chrome://extensions` 重新載入。
- Claim Buzz 無法反覆實測：以本機 fixture 測邏輯；真實按鈕出現時再做一次只讀確認。

## 做法（Approaches）

- **採用**：在既有 extension＋Python bridge 上新增三個命令與一個 dashboard 讀取命令，`core.py` 依設定逐項呼叫。沿用現有權限、配對、最小化視窗與紀錄機制，風險最低。
- 否決：獨立新工具／另開瀏覽器自動化——要重新登入、違反「使用日常 Chrome」的既有需求。
- 否決：只靠網站 tRPC 直接 POST——身分與格式易變，未經 DOM 對照無法確認成功，且與現有安全模型不一致；僅作為 dashboard 讀取的備案。

## 留給實作者

- 三個頁面（`/generate`、post 建立頁、`/user/buzz-dashboard`）的真實選擇器與請求；以只讀調查取得。
- 設定 UI 的版面；紅字橫幅的清除時機。
- dashboard 進度列的解析方式與 Blue 切換方式。
- 版本號（建議 0.3.0）與 `docs/CHANGELOG.md`、README 對應段落更新。
