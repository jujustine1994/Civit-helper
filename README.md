```
/*  ================================  *\
 *                                    *
 *          C  T  H                   *
 *        created by CTH              *
 *                                    *
\*  ================================  */
```

# Civit Helper

Windows 小工具搭配日常 Chrome 擴充功能，每日台灣時間 **04:00** 執行 50 個愛心及追蹤 3 位新作者。使用日常 Chrome 的登入環境，另外開獨立、最小化的工具視窗，結束後關閉；不加入既有視窗的分頁列，不控制滑鼠鍵盤。

## 首次設定

1. 在平常使用的 Chrome 開啟 `chrome://extensions`，打開「開發人員模式」。
2. 按「載入未封裝項目」，選擇本專案的 **`extension`** 資料夾。
3. 在同一個 Chrome 使用者環境正常登入 https://civitai.red/images 。已有登入就不必重登。
4. 安裝排程與「從擴充功能開啟工具」：PowerShell 執行 `install_schedule.ps1`（見下方「排程與取消」；會一併執行 `install_native_host.ps1`）。
5. 雙擊 **`launch.vbs`** 開啟中文 Windows 視窗，按「檢查網站」。
6. 檢查通過後按「立即執行」。手動執行不倒數。

之後開啟工具有兩種方式：雙擊 `launch.vbs`，或點 Chrome 右上角 Civit Helper 圖示 → 「開啟 Civit Helper」（工具已開著就切到前面，不會開第二個）。開啟工具不需要另外「連線」：按「立即執行」等按鈕時，擴充功能會自己連上（Chrome 開著時最慢約 30 秒；Chrome 關著時工具會自動開啟它）。

今天已完成時按「立即執行」，會跳出提示問是否再執行一整輪：選「是」就把今天目標往上加 50 個愛心、3 位追蹤（例如 50/3 → 100/6），中途中斷之後再按「立即執行」會補到新目標；選「否」不做事。只影響當天，04:00 排程照常每天跑 50/3。

執行中可以照常使用 Chrome，包括在自己的分頁逛 Civitai；工具只操作自己的最小化視窗，不搶焦點、不控制滑鼠鍵盤。避免：點開或操作工具那個最小化的 Civitai 視窗、整個關閉 Chrome、登出或切換 Civitai 帳號——這些會讓工具停止（進度保留，可再按「立即執行」補跑）。

若工具正在等待連線、不想等最多 30 秒，可點擴充功能圖示按「連線診斷／立即連接」。更新 extension 程式檔案後，需在 `chrome://extensions` 卡片按「重新載入」，或整個重開 Chrome，才生效。

擴充功能只取得 Civitai 網站、指定本機連接埠及操作工具分頁所需權限，不申請所有網站、cookies 或 debugger 權限。`nativeMessaging` 只用於「開啟 Civit Helper」按鈕：Chrome 透過 HKCU 登錄的 `com.cth.civit_helper`（`native/civit_helper_host.bat` → `civit_helper/native_host.py`）開啟工具視窗，只接受「開啟視窗」一種指令，不能啟動任務；登錄只允許本擴充功能 ID 呼叫，`remove_schedule.ps1` 會一併移除。它不讀取密碼、不自動操作 Google 登入、不修改安全設定。配對設定 `extension/local-config.json` 自動產生，只留本機、不存 Git、不傳網站。請勿分享這個檔案或 `runtime`。

## 介面語言

設定 popup 最上方的 Language 可選繁體中文、简体中文、English、日本語（預設繁中），存於 `state.db`，**重開生效**，同時寫入 `extension/local-config.json` 讓擴充功能 popup 跟著換。執行結果訊息以代碼＋參數存進資料庫（顯示時才翻譯），所以換語言後舊紀錄也會跟著變；語言功能上線前的舊紀錄維持原本的中文。`civit.log` 一律繁中。新增畫面文字走 `civit_helper/locales/*.py` 四個語言檔，`tests/test_i18n.py` 會擋住寫死中文、漏翻與變數不一致。擴充功能內部的中文錯誤訊息只進 log，畫面上由 Python 依錯誤代碼顯示對應語言的訊息。

## 每日項目（勾選）

按視窗上的「設定」開 popup，分頁「每日項目」有五個勾選框（按「儲存」才生效）：愛心 50、追蹤 3 位、領取 Claim Buzz、點 👍 十張、發一篇 Post。愛心與追蹤預設勾選（跟以前一樣）；**後三項預設不勾**，勾了才會在愛心／追蹤之後依序執行。執行中不能更改勾選。五項都不勾，按「立即執行」不會做任何事。

- **Claim Buzz**：`/generate` 左下的 `Claim N Buzz`（N 依會員等級）。按鈕不在就跳過。
- **點 👍 十張**：在 generator 佇列只點 👍（不是愛心），已按過的不會取消；你手動按過的算在 10 張內。
- **發一篇 Post**：隨機挑 generator 的一張圖，按 Post 後等圖片載入完成（約 2 分鐘）才按 Publish，**全自動、公開發布**。同一天最多嘗試 2 次。
- 成功與否以 Buzz Dashboard（Blue 分頁）「Ways to earn」的進度為準：開始前先讀，已滿就跳過；做完再讀，進度增加才算完成。讀不到 dashboard 時，紀錄會註明「未能以 dashboard 核對」。
- **警告**：generator 沒有可發布的圖，或可按 👍 的圖不足 10 張，視窗上方會出現紅字橫幅，執行紀錄也會寫「請去生成圖片」；之後條件恢復（圖片夠了）會自動消失。
- 獎勵項目的失敗只會記在紀錄裡，不影響愛心／追蹤的結果與進度。

## 排程與取消

排程名稱 **CivitHelper_Daily**，台灣時間每天 **04:00** 先顯示 **3 分鐘倒數視窗**。

- 按通知的「關閉／取消這次」或右上角 X：取消當次，進度保留。
- 沒有操作：180 秒後開始執行。
- 僅每天台灣時間 04:00 自動啟動一次；沒有每30分鐘重試、登入觸發或錯過後自動補跑。未完成可由你手動補跑。
- 手動「立即執行」直接開始，不倒數。
- 通知顯示失敗、倒數跨日或台灣時間未到04:00：不執行。

時間包含 `+08:00`，不依賴 Windows 時區。使用目前 Windows 帳號的登入工作階段，不保存 Windows 密碼、不要求管理員權限。關機、登出或休眠時無法執行，錯過04:00就等隔天，不主動喚醒電腦。Chrome 沒開時，執行（排程、手動、檢查網站、連線診斷）會自動以裝有擴充功能的設定檔啟動 Chrome（一般啟動、不帶除錯參數，自動指定設定檔以跳過多設定檔選擇畫面），啟動視窗與工具視窗都由 Windows 端強制最小化；結束後只關閉工具啟動、且仍維持最小化的視窗。Chrome 本來就開著則不另開。若未連線會明確記錄，需補跑請手動啟動。

安裝／更新排程：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\install_schedule.ps1
```

移除本工具排程（保留所有資料）：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\remove_schedule.ps1
```

## 進度與故障恢復

- 隨機打散圖片候選。已按愛心、已追蹤、自己及工具曾追蹤的人會跳過，不取消任何既有操作。
- 愛心達50後不再額外按，繼續尋找尚未追蹤的作者直到3位。
- 必要時換排序及時間範圍，避免重複掃描同批作者；保持頁面原有內容瀏覽範圍。
- 每次工作最多20分鐘，部分完成即時保存。手動及排程補跑共用資料，只補不足數量。
- 操作前寫入意圖，收到對應成功回應並重新讀取狀態才計數。中斷後先核對，不盲目重按。
- 跨日待確認操作算回原日期；追蹤歷史永久保留。綁定帳號，換帳號會停止。
- 工具分頁被關閉、離開 Civitai、需要驗證、網路或連線失敗時停止並記錄，不把搜尋停滯當成「全站沒有可追蹤的人」。
- 工具視窗起始就最小化，結束時只關閉工具自己的視窗。若使用者在工具視窗增加其他分頁，只移除工具分頁，不關閉其他分頁；若標記或視窗歸屬不符，不強制關閉。
- 每日獎勵條件由網站決定；愛心、追蹤與下方的「每日項目」都以視窗上的勾選為準。

## 紀錄與入口

視窗提供「立即執行、登入／重新登入、檢查網站、連線診斷、查看執行紀錄、開啟擴充功能資料夾」。登入按鈕只在正常 Chrome 開啟 Civitai，使用者自行完成登入。

### 擴充功能未連線時

本機工具只在執行、檢查或診斷時才開放連線；平常沒有工作時，擴充功能小視窗顯示「目前沒有執行中的工作（屬正常）」不是故障。真的連不上時用純連線診斷（不開圖片視窗、不按愛心、不追蹤）：

1. 在Windows工具按「連線診斷」，或執行下方 `app.py doctor`。
2. 在 `chrome://extensions` 確認卡片版本與 `extension/manifest.json` 相同（目前 0.3.0），不同就按↻。
3. 點Chrome右上角拼圖 → Civit Helper →「連線診斷／立即連接」。
4. 成功時Windows工具會回報「擴充功能連線成功」；失敗時擴充功能顯示階段、HTTP狀態及安全的診斷文字，可複製給維護者。

`runtime/connection-diagnostic.json` 保存Windows端診斷，區分完全沒有請求、配對遭拒、已連線但命令逾時。診斷不包含token、密碼或cookie。「連線成功」只代表通訊正常，不代表網站任務完成。

給人看的執行紀錄：視窗按「查看執行紀錄」，封面也會顯示「上次執行」；技術細節在 `runtime/logs/civit.log`；每次執行一行，列時間、排程／手動、結果、這次愛心與追蹤數、當日累計、耗時，失敗才寫原因。今天已完成時按「立即執行」會記一筆「今天已完成，不需要再執行」。
技術 log（給 AI／除錯）：`runtime/logs/civit.log`，每日輪替、保留30份。當日進度與待確認操作：`runtime/state.db`。最新只讀診斷：`runtime/diagnostic.json`。啟動層錯誤：`runtime/launcher.log`。

關閉 Windows 工具主視窗不會取消已開始的工作；要取消尚未開始的排程，請關閉獨立的3分鐘倒數通知。相同時間只能有一個工作。

## 維護

Python：`%USERPROFILE%\venvs\CivitHelper\Scripts\python.exe`。

```powershell
& "$env:USERPROFILE\venvs\CivitHelper\Scripts\python.exe" app.py status
& "$env:USERPROFILE\venvs\CivitHelper\Scripts\python.exe" app.py doctor
& "$env:USERPROFILE\venvs\CivitHelper\Scripts\python.exe" app.py inspect
& "$env:USERPROFILE\venvs\CivitHelper\Scripts\python.exe" app.py run
& "$env:USERPROFILE\venvs\CivitHelper\Scripts\python.exe" -m unittest discover -s tests -v
```

舊專用 Chrome adapter 及登入函式暫留作測試參照，預設程式不再使用。`runtime/chrome-profile` 是舊測試資料，不是日常 Chrome。網站實際愛心、追蹤及任務計數，需載入擴充功能後登入實測；單元測試通過不等於網站任務已完成。

### 0.2.2 資料格式修正與建置

Civitai會混用superjson與devalue回應，0.2.2已加入標準devalue parser，同時處理圖片清單、狀態及成功回應。更新後在Chrome卡片按↻確認版本0.2.2；不必重新安裝或登入，權限不變。

`extension/page.mjs` 是可直接載入的生成檔，不需使用者安裝Node套件。維護者修改 `extension/page_source.mjs` 後執行 `npm ci --ignore-scripts` 和 `npm run build`；建置會把parser包進序列化函式，保留 `DEVALUE-LICENSE.txt`，避免MAIN world依賴模組閉包。

官方格式依據：[Civitai union transformer](https://github.com/civitai/civitai/blob/main/src/shared/utils/trpc-union-transformer.ts)。

參照：[Chrome scripting](https://developer.chrome.com/docs/extensions/reference/api/scripting)、[alarms](https://developer.chrome.com/docs/extensions/reference/api/alarms)、[Civitai 官方原始碼](https://github.com/civitai/civitai)。

## 開發維護入口

AI 初始化、任務導航、修改界線及驗證要求見 [AGENTS.md](AGENTS.md)。詳細操作與調查文件維持既有位置。本機設定、金鑰與執行資料的排除項目以 [.gitignore](.gitignore) 為準。
