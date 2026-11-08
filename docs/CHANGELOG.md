# CHANGELOG — Civit helper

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
