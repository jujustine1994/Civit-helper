# AI 工作入口 — Civit helper

Civit Helper；用途、需求與常用指令查 README 對應段落。

## 初始化（同一對話一次）

1. 本檔與工具已注入的入口視為已讀；若有根目錄 `PROGRESS.md`，只讀本次任務相關交接，續作時先確認位置。
2. 讀 `C:/Users/CTH/.claude/project-rules/templates/doc-init-protocol.md` 的「通用規範」「執行紀律」「共用程式碼庫」；再讀 `C:/Users/CTH/.claude/project-rules/general.md` 的「權限與全域存取規範」「資安規則」。詳細技巧依觸發條件載入。定位時只列標題，再擷取並輸出指定章節；不得以輸出全檔代替按需閱讀。
3. 依下表讀任務相關章節及要修改的檔案，不預載完整 README、架構、TODO 或歷史。回指已讀入口、類型規則或模板不重啟初始化，不執行共用檔「沒有 AGENTS」流程。

## 任務閱讀範圍

下列全域相對路徑均以 `C:/Users/CTH/.claude/project-rules/` 為基準；本機詳細規則維持原位置，不複製第二套。

| 任務 | 修改／執行前閱讀 |
|---|---|
| README／文件 | 要改的完整段落；更新 README 前讀 `signature.md`，保留 CTH 簽名；文件位置規範見 `templates/doc-init-protocol.md`「文件放置位置」，不為套範本搬檔 |
| 程式／功能 | README 對應功能／維護段落；若有 `TODO.md`，讀相關問題與刻意保留的設計；再讀要修改的程式，不能憑歷史敘述推定現行行為 |
| GUI／多語言／log | README「維護」「紀錄與入口」與本檔既有例外；`windows-tool.md`「多語言（i18n）」「執行紀錄（log）」的適用資料／資安要求，勿改造成 skeleton 或取消本地 log 設計 |
| 啟動／依賴／環境 | README「首次設定」「維護」與本檔既有例外；不補建 launcher.ps1 或自動重建手動 venv，調整結構先確認 |
| 新檔／結構／發布 | `windows-tool.md`「專案目錄結構」「專案文件規範」；建立程式檔先讀 `signature.md`；發布另讀 `windows-tool/windows-tool-release.md`，推 tag／建 Release 依既有要求確認 |
| 待辦／續作／追溯 | 若有 `TODO.md`，讀相關項目；有 `PROGRESS.md` 時讀相關交接；只有追溯原因時才查 CHANGELOG 對應日期 |

`windows-tool.md` 的其餘適用限制仍生效；任務跨範圍就合併相關章節，並遵守下方本地界線。全域安全、隱私、權限、原稿與手改內容保護不因精簡閱讀取消。

## 既有結構例外（從 README 承接）

**既有差異（2026-10-19）：本專案建立時未套用 windows-tool 規則，以下差異是既有現況，不是錯誤。**除錯時以 `README.md` 與程式碼為準，不要自行「修正」成規則檔寫法；要調整結構需先問使用者並逐項進行。

| 規則檔要求 | 本專案現況 |
|---|---|
| 薄 BAT ＋ `launcher.ps1`、首次自動用 uv 建 venv | 雙擊 `launch.vbs`（pythonw，無主控台視窗）；venv `%USERPROFILE%\venvs\CivitHelper` 為手動建立 |
| `logs/app.log` 單檔累積、英文訊息 | `runtime/logs/civit.log` 每日輪替保留 30 份、中文訊息 |
| 原始碼 `src/`、文件 `docs/`（ARCHITECTURE／CHANGELOG／TODO） | 原始碼 `civit_helper/`、入口 `app.py` 在根目錄；`TODO.md` 在根目錄，`docs/` 保留個別調查紀錄，本輪另新增 `docs/CHANGELOG.md` |
| README 套模板 | 保留既有內容，本輪僅補簽名與入口連結 |
| tkinter UI pattern（skeleton／pattern_*.py） | `civit_helper/gui.py` 是 tkinter，但未依 pattern 庫建立 |

## 操作與隱私界線

- `TODO.md` 是目前其他對話尚未提交的本機文件，存在才讀，不因入口遷移將它加入 Git 或補建第二份。
- 修改 Chrome、Native Messaging、排程、帳號或狀態計數前，讀 README「首次設定」「排程與取消」「進度與故障恢復」「紀錄與入口」「維護」相關段落；若有 `TODO.md`，再讀相關項目；具體調查才讀 `docs/` 對應紀錄。
- 不自動操作 Google 登入、不讀取密碼／cookies、不修改安全設定；配對檔與 runtime 僅本機保存。只操作／關閉已確認歸屬的工具分頁與視窗，不觸碰使用者分頁。
- 換帳號或需要驗證即停止；意圖、成功回應與重新讀取狀態三者核對後才計數，中斷不盲目重按。Native Messaging 只開啟視窗，不授權啟動任務。
- 入口維護不授權操作愛心／追蹤、排程、Chrome 或登錄檔；不以單元測試通過宣稱網站任務完成。既有例外優先用於技術閱讀，不取消通用安全與權限規範。

## 驗證與收尾

- 純文件：重讀修改段落，檢查引用路徑／章節、閱讀範圍、無重複初始化／循環載入；跑 `git diff --check`，核對只含本次差異。
- 程式：先查 README 維護指令及任務文件的驗證要求，既有一鍵檢查優先；單元測試入口為 `tests/`；再依 `templates/execution-protocol.md` 驗收受影響功能，不以單元測試取代 GUI／啟動器／真實輸出驗證。不為文件驗收執行有副作用的工具。
- 安全：檢查 `.gitignore` 排除 `.env`、`*.pem` 及實際金鑰／個人設定／執行資料；不輸出敏感內容，發布前確認未被追蹤。不刪 `scripts/` 腳本，修改 README 或腳本前先查現有 `scripts/README.md`（若有）。
- 在 `docs/CHANGELOG.md` 記錄本次變更；架構／行為有改才同步架構文件。TODO 完成項先記 CHANGELOG 再移除，不刪設計判斷。保留其他對話的未提交改動，只暫存本次檔案／差異，不 push。
- 未執行的檢查明列未實測，不沿用舊測試數。入口遷移不授權修改程式、套件、部署、外部工具、原稿或正式資料；功能任務另依當次授權處理。
