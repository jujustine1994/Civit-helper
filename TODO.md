# 接手 TODO（2026-10-19，Asia/Taipei）

## 待辦（2026-10-21）

- [ ] **介面多語言（2026-12-07 新增）**：GUI 與使用者看得到的文字（勾選項目、狀態、警告、執行紀錄說明、擴充功能 popup）增加英文（eng）、日文（jpn）、簡體中文，現有為繁體中文。做法待定：文字集中成語言表、GUI 加語言選擇並存在 `state.db` 設定；先把散在 `gui.py`、`rewards.py`、`history.py`、`core.py` 的中文字串抽出，行為不變。

- [ ] **擴充功能「開啟 Civit Helper」按鈕實測（0.2.6，尚未 commit）**：native host 已登記 HKCU（`install_native_host.ps1` 已執行）；以模擬 Chrome 呼叫（`cmd /d /s /c ""host.bat" origin"`）測過「工具已開著 → focused」。尚未測：使用者重新載入擴充功能後，在工具關閉狀態按按鈕 → 視窗開啟，且 host 結束後 GUI 不被 Chrome 的 job 一起關掉（已加 `CREATE_BREAKAWAY_FROM_JOB`，失敗才退回不含此旗標）。測過再 commit。
- [ ] **04:00 排程在 Chrome 關閉時自動開啟尚未在排程情境遇過**：手動實測 run_id=37、44 成功；2026-10-21 run_id=47 當時 Chrome 本來就開著（log 無 `daily Chrome was closed`）。下次使用者睡前關 Chrome 後看 log 確認。
- [ ] 載入逾時（run_id=28）若再出現：考慮把 `LOAD_TIMEOUT` 當可重試、換下一個目標。

## ✅ 2026-10-20～21 使用體驗

- 今天已完成時按「立即執行」：以前不寫紀錄，看起來沒反應；現在記「今天已完成」，GUI 再問是否加跑一整輪（目標以 `metadata` 的 `targets:<day>` 存，例如 100/6；排程永不加跑，隔天回 50/3）。
- 給人看的紀錄：GUI「查看執行紀錄」表格（2026-12-07 起不再產生 `執行紀錄.txt`）；`civit.log` 保留為技術 log 分頁。
- 擴充功能閒置時的「Failed to fetch」改為「目前沒有執行中的工作（屬正常）」（worker 狀態 `idle`、popup 同步）。
- Bridge 先監聽、再開 Chrome：實測工具視窗在 Chrome 啟動 8 秒後出現（原 24～33 秒）。
- 公版模板 review（`~/.claude/project-rules/windows-tool/chrome-extension-bridge/`）已交給使用者；重點：`keepMinimized` 實測無效、`querySelector` 需唯一性檢查、切換型按鈕不可重試點擊。

## ✅ 2026-10-20 Chrome 關閉時自動啟動（0.2.4）

- `civit_helper/daily_chrome.py`：Chrome 沒在跑才啟動（tasklist 查詢失敗視為開著）；`--profile-directory` 指向裝有擴充功能的設定檔（使用者有兩個設定檔，不指定會卡在選擇畫面）；`--no-startup-window` 實測會讓 Chrome 數秒內自行結束，不採用。
- 工具視窗：Chrome 會忽略擴充功能的 `state:'minimized'`（實測 IsIconic=False，連 `windows.update` 補強也無效）。改由 `remote_site.py` 在 init 期間偵測新出現的 Chrome 視窗並以 Win32 最小化，換頁／操作後再確認。
- 實測 run_id=37：Chrome 關閉狀態啟動，啟動視窗與工具視窗全程最小化，結束後 Chrome 完全退出。48 項測試通過。

## ✅ 2026-10-19 14:54 已實測成功（0.2.3）

- 根因：圖片頁每則留言（`#comment-<id>`）也有 Heart／Add reaction 按鈕。0.2.3 的 `heartButton()` 排除留言內按鈕，仍保留唯一性檢查與 POST 目標攔截。新增測試 `test_comment_reaction_buttons_do_not_make_image_heart_ambiguous`，完整 42 項通過。作者頁實測只有一顆 Follow。
- 擴充功能已由 Windows UI Automation 按 `chrome://extensions` 上 Civit Helper 卡片的重新載入，doctor 確認 0.2.3。
- run_id=28：heart 31、follow 3 後，單頁載入逾時（45 秒）中止；run_id=29 補完，result=complete，heart=50、follow=3、pending=0，工具視窗已關閉。
- 已 commit（f33b270）。以下舊內容保留作紀錄。

## 使用者目前要求

使用者已明確授權「幫我測試到成功」：修正後實際執行，確認當天 50 個愛心、3 個新追蹤完成。因額度不足換模型，要求先寫下交接。目前尚未成功，不要把本機測試通過等同實際每日任務完成。

## 最新阻礙與證據

- run_id=25，2026-10-19 12:11:37 開始，12:12:01 結束：`愛心按鈕不唯一，停止以避免操作錯誤。`，progress heart=0、follow=0。
- `extension/page_source.mjs` 的 `heartButton()` 在整個 document 搜尋可見的 `button[aria-label="Heart reaction"]`，多於一個就中止。尚未取得實際 DOM，不能斷言重複來源，也不要直接改成點第一個。
- 最近兩次嘗試啟動 `app.py doctor` 均未執行：自動核准審查服務回覆 `Selected model is at capacity`。這是審查服務故障，不是使用者拒絕授權、也不是判定操作不安全；不可繞過審查。換模型後可正常重試原操作。
- 本次只有讀檔，沒有修改按鈕定位，也沒有送出愛心／追蹤。

## 接續工作

- [ ] 重試只讀連線診斷，確認 Chrome 實際載入版本；磁碟 manifest 為 0.2.2。
- [ ] 透過工具擁有的最小化視窗取得實際圖片頁按鈕與祖先結構，找出多個愛心按鈕各屬於哪個區塊。必要時新增只讀診斷命令；不要擷取或記錄密碼、cookie、token、完整圖片內容。
- [ ] 用真實結構建立失敗案例，再修正目標圖片的按鈕定位。保留多義時停止、帳號／日期／截止時間檢查與 POST 精確目標攔截；不能隨便點第一個按鈕或移除防護。
- [ ] 如有改擴充功能：修改 `extension/page_source.mjs`，執行 `npm.cmd run build` 產生 `extension/page.mjs`；不要只改生成檔。更新版本並請使用者在 chrome://extensions 按重新載入（目前無可靠自動重新載入途徑）。
- [ ] 跑相關測試，再跑完整測試；接著實際手動執行，逐項確認網站狀態與持久化進度。
- [ ] 若追蹤按鈕也出現多義，用同樣方式調查實際作者頁，不能猜測修正。
- [ ] 最終確認當日 heart=50、follow=3、run result=complete、工具視窗已關閉，記下 run_id 與驗證證據。

## 已完成，避免重做

- 0.2.1 修復 Chrome 省略 Origin 時的配對：使用自訂擴充功能來源標頭。run_id=23 已成功 ping 0.2.1，paired=true；舊的 invalid_origin 紀錄不代表目前仍失敗。
- run_id=24 的圖片清單格式錯誤已在 0.2.2 修正：Civitai 混用 devalue 字串與 superjson；使用官方 devalue 套件解析讀取和操作回應，不是 eval。
- 0.2.2 曾完整通過 41 項測試，並經獨立程式碼審閱；但真實網站首次操作仍遇到上面的按鈕多義。
- 最新實作 commit：`f06d5d8`。此 TODO 之前工作目錄乾淨。
- 參考：`docs/2026-10-19-devalue-fix.md`、`docs/2026-10-19-connection-investigation.md`、README。

## 不可變更的需求

- 使用日常 Chrome 擴充功能，ID `jlnbjhdpocefkcpgiegdhmanhpekgmki`；不是另開需要重新 Google 登入的獨立 profile。
- 工具建立獨立、最小化、不搶焦點的 Chrome 視窗；不要把分頁加進使用者現有視窗。結束只關閉工具自己的視窗／分頁（畫面可能含成人內容）。
- 每日台灣時間 **04:00**，排程先倒數 180 秒；關閉通知即取消。手動執行不倒數。
- 不可加入白天重試、登入觸發或錯過時間補跑。最近驗證的下一次排程是 2026-10-20 04:00。修程式不需重新註冊排程，也不要現在啟動 scheduled。
- 隨機 50 個愛心、3 個未追蹤作者；跳過既有反應、已追蹤、自身及歷史紀錄，作者不足時繼續找其他圖片／作者。
- 保留 log、SQLite 進度、意圖與待確認機制；中斷後不能盲目重點 toggle。手動入口可補執行。
- Chrome 必須開著的限制目前仍存在；不要宣稱已驗證 Chrome 完全關閉時可自動啟動。

## 命令與程式位置

PowerShell，工作目錄 `C:\Users\CTH\Documents\Code\Civit helper`，使用 `login:false` 避免 shell profile 干擾。

```powershell
& 'C:\Users\CTH\venvs\CivitHelper\Scripts\python.exe' app.py doctor
& 'C:\Users\CTH\venvs\CivitHelper\Scripts\python.exe' app.py inspect
& 'C:\Users\CTH\venvs\CivitHelper\Scripts\python.exe' app.py run --source manual
& 'C:\Users\CTH\venvs\CivitHelper\Scripts\python.exe' app.py status
& 'C:\Users\CTH\venvs\CivitHelper\Scripts\python.exe' -m unittest discover -s tests -v
npm.cmd run build
```

`doctor` 只 ping，不操作網站；`inspect` 只讀與探測控制項（可能開啟表情選單），不送出反應。`run` 才執行真實任務。一次只能有一個執行持有 runtime/run.lock，不能同時開兩個 bridge。

- `extension/worker.js`：Chrome 專用視窗、導航、命令派送、配對輪詢。
- `extension/page_source.mjs`：頁面內讀取、按鈕定位、POST 目標攔截與確認。
- `civit_helper/remote_site.py`：Python／擴充功能橋接。
- `civit_helper/core.py`、`state.py`：任務、去重、進度與 log。
- `tests/test_extension.py`：實際 Chrome 本機 fixture 測試。
- `runtime/research/Reactions.tsx`、`ReactionButton.tsx` 等：之前下載的 Civitai 原始碼，僅供參考，仍需核對現場結構。
- `extension/local-config.json` 含配對 token，不可輸出／提交。runtime 與 node_modules 亦不提交。

## 其他使用者討論

使用者問過 BAT 是否能手動開工具，已說明可行並給範例；尚未要求建立 BAT 檔。現有手動入口由 launch.vbs 啟動 pythonw GUI，排程直接啟動 pythonw；不是打包 EXE。
