# CHANGELOG — Civit helper

## 2026-10-25 — README／AGENTS 分工遷移

- 新增根目錄 AGENTS：承接一次性初始化、按任務閱讀、修改界線與驗證入口；引用既有規則正本，README 保留給人的介紹、安裝與操作，不再以 windows-tool 欄位啟動舊預讀。
- README 的既有 windows-tool 差異表移至 AGENTS，保留手動 venv、原目錄、輪替中文 log、Chrome 視窗歸屬、配對與登入界線。
- 保留安全、隱私、修改權限、原稿／手改內容、CTH 簽名與功能驗證要求；金鑰忽略項目已核對，僅補實際缺項，未搬移既有文件、未改程式／套件／部署或其他對話的變更。
- 靜態驗證：引用路徑／章節、必要限制承接、README 使用內容與本次差異核對通過；`git diff --check` 通過，無重複初始化或循環載入。純文件遷移未跑 pytest／GUI 或其他功能操作，不沿用歷史測試數。
- 新對話：Codex CLI read-only／ephemeral 實測自動注入本專案 AGENTS，僅讀指定共用章節及說明段落，未讀 TODO／歷史；保留 launch.vbs、手動 venv 與 tkinter 結構例外，未改檔或操作網站。首次 profile 錯誤後以無 profile／Python UTF-8 正常讀取。
