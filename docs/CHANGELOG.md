# CHANGELOG — Civit helper

## 2026-12-08 — 介面多語言（繁中、简中、English、日本語）

- 新增 `civit_helper/i18n.py`（`t()` 查表、`msg()` 產生訊息代碼、`render()` 顯示時翻譯）與 `civit_helper/locales/{zh_tw,zh_cn,en,ja}.py`（各 201 條）。語言存 `state.db` metadata `language`，設定 popup 最上方選擇，重開生效；預設繁中，首次不彈選語言視窗。
- 已存的訊息（`runs.message`、`warnings`、例外文字）改存 `⟦key|{json}⟧` 代碼，GUI／紀錄表／`app.py` 輸出時才翻譯；舊的純中文紀錄原樣顯示。獎勵分隔符 `REWARD_MARK` 同步改成代碼（相容舊的 `｜獎勵：`）。
- 擴充功能錯誤：`bridge.command` 依錯誤代碼（`ext.<CODE>`，22 個）顯示對應語言訊息，擴充功能原本的中文詳情只寫進 civit.log。擴充功能 popup 自帶四語表，語言由 `local-config.json` 的 `language` 決定（開 popup 即生效，不必重新載入）。
- 技術 log（`civit.log`）、排程工作描述固定繁中，集中在 `civit_helper/logtext.py`。
- 新增 `tests/test_i18n.py`（四語 key／變數一致、真的有翻、程式碼不得寫死中日文、不得遮蔽 `t`、代碼來回、語言存檔）。完整 unittest 131 項通過；四語 GUI 以腳本建置（主視窗、設定、紀錄視窗）無殘留 key。
- 未實測：真實 Chrome 的擴充功能 popup、換語言後「立即重啟」流程、排程倒數視窗各語言版面、日文字型顯示（JhengHei UI 缺字時可能退回系統字型）。

## 2026-12-08 — 手動執行一律重置愛心／追蹤計數

- 原因：技術問題可能讓計數失準，手動重跑時要從 0 重算。
- 行為：GUI「立即執行」（`--source manual`）開跑前呼叫 `Store.reset_day`：在 `metadata` 寫 `resets:<day>` 時間戳，`progress` 只算該時間之後 confirmed 的愛心／追蹤，並清掉當天 `targets:`。`actions` 紀錄不刪，「已按過不重複」去重與歷史表（當天累計依各 run 結束時的最近一次重置計算）不受影響。Claim／👍／Post 獎勵不重置。排程（`--source scheduled`）不重置。
- 移除：GUI「要再執行一整輪嗎？」詢問與 `--extra-round`（已被自動重置取代）；`Store.add_round` 暫留未使用。
- 追加：每日項目勾選移到首頁「設定」按鈕的 popup（分頁「每日項目」），按「儲存」才寫入，「取消」放棄；首頁不再放勾選區（原本的白邊問題一併消失）。
- 驗證：unittest 119 項通過（新增 `test_reset_day_zeroes_counters_and_reruns_on_new_targets`）。GUI 與真實網站未實測。

## 2026-12-06 — 愛心／追蹤找不到按鈕時重新整理重試

- 症狀：12-06 04:00 排程 run 106 愛心做到 26/50、追蹤 3/3 後，以「找不到可靠的操作入口」（`BUTTON_MISSING`）中止。端點修正（trpc-go）已生效，這是另一個問題，疑為頁面當下沒載好。
- 修正：`BridgeSite.apply`（`remote_site.py`）遇到 `BUTTON_MISSING` 時重新載入該頁再試，最多 3 次（`PAGE_ATTEMPTS`，即首次＋重整 2 次）。`BUTTON_MISSING` 一律發生在點擊之前，重試不會重複送出。每次重試前重查愛心／追蹤狀態、重查執行時窗；其他錯誤（如 `AMBIGUOUS`）不重試。3 次都失敗仍照舊中止、保留進度。
- 驗證：完整 unittest 113 項通過（新增 5 項）。真實網站待下次排程確認。
- 真實網站驗證紀錄：run 105（手動）Claim Buzz 25/25、👍 10/10 經 dashboard 核對成功；Post 尚未實測。
- 追加（同日）：手動 run 107 的獎勵結果出現「未能以 dashboard 核對」。實測同一流程連讀 3 次，2 次成功、1 次 `DASHBOARD_UNREADABLE`，判斷為頁面尚未載入完成就按 Blue、點擊落空。修正：`rewardsProgress` 每 2.5 秒重按 Blue 直到選取成功；`BridgeSite.reward_progress` 讀不到時重新載入再讀，最多 3 次（唯讀，可安全重試）。測試 115 項通過。需在 `chrome://extensions` 重新載入擴充功能。
- 注意：run 107 的 Post 顯示 `timeout`（等了 300 秒仍未確認發布），dashboard Post 仍 0/25，原因待查，Post 流程尚未驗證成功。
- Post 實測（12-07）：run 107、108 的 Post 都 `timeout`（等 300 秒 Publish 沒變可按）。手動開啟 Helper 留下的草稿 `/posts/32929308/edit`，Publish 為可按狀態，手動點擊後成功發布、dashboard 跳出「25 Buzz has been added」。結論：網站流程正常，問題在工具分頁看不到可按的 Publish。`publishPost` 等待時新增診斷（visibility、Publish 是否存在／disabled），Python 寫入 log（「Publish 尚未可按」）。尚未修正，待下次實測看診斷結果；需重新載入擴充功能。
- Post 根因（12-07 實測確認）：工具視窗最小化時，Civitai 不會把 generator 的圖片匯入新貼文（草稿 `0 / 20 files`），Publish 永遠是灰的。把頁面報告為「可見」無效（`forceVisible` 保留作為輔助）。修正：`worker.js` 只在 `startPost`／`publishPost` 兩個步驟把工具視窗還原（不搶焦點），`create_post` 結束後再最小化。實測發布成功，耗時 16 秒。副作用：排程跑到 Post 時視窗會在畫面上出現約 1～2 分鐘。愛心、追蹤與其他獎勵的視窗行為不變。
- 殘留：run 107、108 與測試共留下 4 篇空草稿（無圖片），未發布，可在網站刪除。
- 發現：Civitai 每日進度約在台灣時間 08:00（UTC 午夜）換日，而排程是 04:00，兩者錯開；手動補跑時 Helper 的「今天」與網站的「今天」不一致（推論，未經官方資料確認）。

## 2026-12-05 — 修正圖片來源端點改名（trpc → trpc-go）

- 症狀：2026-12-05 04:00 排程 run 101 與手動 run 103 皆以「尚未取得網站圖片來源」中止，愛心／追蹤 0。
- 根因：Civitai 的圖片 feed 請求改走 `/api/trpc-go/image.getInfinite`，`worker.js` 只監聽 `/api/trpc/image.getInfinite`，init 拿不到 headers。實測兩個路徑的 GET 讀取目前都回 200。
- 修正：`worker.js` 的 webRequest 篩選與路徑判斷兩個都收（`FEED_PATHS`）；回歸測試加在 `tests/extension_window_fixture.mjs`（舊 worker 失敗、新 worker 通過）。需在 `chrome://extensions` 重新載入。

## 2026-12-05 — 每日獎勵擴充（0.3.0）

- 新增 GUI 勾選：愛心、追蹤（預設勾，行為不變）、Claim Buzz、點 👍 十張、發一篇 Post（預設不勾）。設定存於 `state.db` metadata；未勾的愛心／追蹤目標讀取時歸零，`add_round` 仍用原始目標。
- 擴充功能新增命令 `rewardsProgress`（讀 dashboard Blue 進度，必須先確認 Blue 選取才解析）、`claimBuzz`、`thumbsUp`、`startPost`、`publishPost`；`civit_helper/rewards.py` 於愛心／追蹤之後執行，各項獨立，失敗只寫紀錄。
- 警告：無圖可發、👍 不足 10 張 → GUI 紅字橫幅＋執行紀錄；條件恢復自動清除。
- 設計／計畫／調查：`docs/superpowers/specs/2026-12-05-daily-rewards-design.md`、`docs/superpowers/plans/2026-12-05-daily-rewards.md`、`docs/2026-12-05-rewards-recon.md`。
- 驗證（本機）：完整 unittest 108 項通過（含 playwright fixture）。**真實網站尚未驗證**：Claim 點擊、👍 實際請求、Post 編輯頁與 Publish 判斷、發布後 dashboard 進度——見調查文件第 4 節。
- 需在 `chrome://extensions` 重新載入擴充功能（0.3.0）。
- 註：`extension/manifest.json`（0.2.6→0.3.0）與 `README.md` 含其他對話尚未提交的 0.2.6 變更，本輪未一併提交。

## 2026-11-09 — 修正愛心被誤擋（Civitai 端點改名）

- 症狀：排程 run 72、手動 run 73/74 皆以「按鈕請求與預定圖片或作者不一致」中止，愛心 0。
- 根因：Civitai 將愛心 mutation 由 `reaction.toggle` 改名為 `reaction.toggleWithPoints`（input 欄位不變），fetch 守衛只認舊名稱；新端點回應為 `{"result":"created"}`，原確認條件只認字串 `created`。
- 修正：`page_source.mjs`（及 build 後 `page.mjs`）守衛同時接受兩個端點名稱，確認條件接受 `created` 或 `{result:"created"}`；圖片 ID／reaction／單一 input 檢查不變。WRONG_TARGET／UNCONFIRMED 訊息附被擋請求與回應摘要（各至多 300／200 字）供日後診斷。
- 驗證：真實網站手動 run 76 完成愛心 50/50、追蹤 3/3。pytest（playwright）本機未安裝，未跑；`civit_helper/site.py` 備用路徑仍用舊端點名稱，未改。

## 2026-10-25 — README／AGENTS 分工遷移

- 新增根目錄 AGENTS：承接一次性初始化、按任務閱讀、修改界線與驗證入口；引用既有規則正本，README 保留給人的介紹、安裝與操作，不再以 windows-tool 欄位啟動舊預讀。
- README 的既有 windows-tool 差異表移至 AGENTS，保留手動 venv、原目錄、輪替中文 log、Chrome 視窗歸屬、配對與登入界線。
- 保留安全、隱私、修改權限、原稿／手改內容、CTH 簽名與功能驗證要求；金鑰忽略項目已核對，僅補實際缺項，未搬移既有文件、未改程式／套件／部署或其他對話的變更。
- 靜態驗證：引用路徑／章節、必要限制承接、README 使用內容與本次差異核對通過；`git diff --check` 通過，無重複初始化或循環載入。純文件遷移未跑 pytest／GUI 或其他功能操作，不沿用歷史測試數。
- 新對話：Codex CLI read-only／ephemeral 實測自動注入本專案 AGENTS，僅讀指定共用章節及說明段落，未讀 TODO／歷史；保留 launch.vbs、手動 venv 與 tkinter 結構例外，未改檔或操作網站。首次 profile 錯誤後以無 profile／Python UTF-8 正常讀取。
