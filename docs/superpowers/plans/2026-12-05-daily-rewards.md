# 每日獎勵擴充 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 讓使用者在 GUI 勾選要自動做哪些每日項目：愛心 50、追蹤 3、Claim Buzz、👍 十張、發一篇 Post，並以 Buzz Dashboard 進度核對成功。

**Architecture:** 沿用 extension（`page_source.mjs`／`worker.js`）＋ Python bridge。新增四個頁面命令（讀 dashboard、領 Claim、點 👍、發 Post）；新增 `civit_helper/rewards.py` 依設定逐項執行，各項獨立 try；設定、獎勵完成標記與警告存在 `state.db` 的 `metadata`。主任務（愛心／追蹤）流程與去重不變，只是目標可被設定歸零。

**Tech Stack:** Python 3（unittest、tkinter、sqlite3）、Chrome MV3 extension、esbuild 打包（`npm.cmd run build`）。

**Spec:** `docs/superpowers/specs/2026-12-05-daily-rewards-design.md`

## Global Constraints

- 新三項（Claim／👍／Post）預設**不勾**；愛心、追蹤預設勾（等同現狀）。
- 順序：愛心／追蹤 → Claim Buzz → 👍 → Post。任一獎勵失敗不得改變主任務 `result['status']` 與進度。
- 👍 最多 10 張；Post 全自動，等 Publish 變可按（約 2 分鐘，上限 5 分鐘），**不重試點擊**。
- 成功判定：Buzz Dashboard **Blue** 分頁「Ways to earn」進度增加；讀不到才退回意圖＋回應機制並註明。
- 警告（無圖可發、可 👍 不足 10）：寫執行紀錄＋GUI 主視窗紅字橫幅，不用彈窗。
- 保留帳號綁定、跨日／20 分鐘上限（`windowValid`）、唯一性檢查、POST 目標攔截、不盲目重按 toggle。
- 修改 `page_source.mjs` 後必須 `npm.cmd run build` 產生 `page.mjs`；版本升 `0.3.0`（`extension/manifest.json`）；使用者需在 `chrome://extensions` 重新載入。
- 不 push；其他對話有未提交改動（0.2.6：`manifest.json`、`popup.*`、README 等）——共用檔用 `git add -p` 只暫存本次差異。不刪 `scripts/`。不輸出 `extension/local-config.json`。
- 單元測試通過 ≠ 網站任務完成；真實驗證在 Task 8。

## Review Focus

- 設定 JSON 缺失／損壞 → 回預設值，不崩潰（Task 1）。
- 五項全不勾 → 不開 Chrome，紀錄「未選擇任何項目」（Task 6）。
- Dashboard 停在 Yellow、切 Blue 失敗 → 視為讀不到，絕不拿 Yellow 數字當 Blue（Task 3）。
- Claim 進度已滿 → 靜默跳過；進度 0/N 但無按鈕 → 記錄「應可領取但找不到按鈕」（Task 4）。
- 👍 圖片已按過或不足 10 張 → 只點未按過的；不足則 partial＋警告，且不取消既有 👍（Task 5）。
- Post：Publish 一直不可按 → 逾時失敗，不重按、不重複建立貼文；同日最多嘗試 2 次（Task 6）。
- 愛心／追蹤其一取消勾選，`execute()` 不得因搜尋另一項而卡到 stalled 以外的狀態（Task 1、6）。
- 跨日／帳號變更發生在獎勵途中 → 停止，不送出（Task 3–5）。

---

## File Structure

| 檔案 | 責任 |
|---|---|
| `docs/2026-12-05-rewards-recon.md`（新） | 只讀調查結果：選擇器、請求、Blue 切換方式 |
| `civit_helper/state.py`（改） | settings、reward 完成標記、warnings、`day_targets` 套用設定 |
| `civit_helper/rewards.py`（新） | `run_rewards()`、各獎勵流程、警告判斷 |
| `civit_helper/remote_site.py`（改） | `BridgeSite` 新增 `reward_progress/claim_buzz/thumbs_up/create_post` |
| `civit_helper/core.py`、`app.py`（改） | 設定生效；執行完呼叫 `run_rewards`；done_today 判斷含獎勵 |
| `civit_helper/gui.py`（改） | 五個勾選框、紅字橫幅 |
| `extension/page_source.mjs`、`worker.js`、`manifest.json`（改） | 新命令、可導航路徑、版本 |
| `tests/test_rewards.py`（新）、`tests/test_core.py`、`tests/test_extension.py`（改） | 對應測試 |

---

### Task 1: 設定、獎勵標記、警告（state）

**Files:**
- Modify: `civit_helper/state.py`
- Test: `tests/test_rewards_state.py`（新）

**Interfaces:**
- Produces（`Store` 方法）：
  - `SETTING_KEYS = ('heart','follow','claim','thumbs','post')`；`DEFAULT_SETTINGS = {'heart':True,'follow':True,'claim':False,'thumbs':False,'post':False}`（module level）
  - `settings() -> dict[str,bool]`：讀 `metadata['settings']`，缺失／非 JSON／缺鍵一律補預設
  - `set_settings(values: dict[str,bool]) -> None`
  - `reward_done(day: str, name: str) -> bool`、`mark_reward(day, name, value='done') -> None`（key `reward:<day>:<name>`）、`reward_attempts(day, name) -> int`、`add_reward_attempt(day, name) -> int`（key `attempt:<day>:<name>`）
  - `rewards_pending(day) -> list[str]`：已勾選且今天未 done 的 `claim/thumbs/post`
  - `set_warning(code: str, message: str) -> None`、`clear_warning(code) -> None`、`warnings() -> dict[str,str]`（key `warnings`，JSON）
  - `day_targets(day)` 改為：原值再把設定中未勾選的 `heart/follow` 設為 0（`add_round` 仍用原始 `TARGETS`，不受影響）

- [ ] **Step 1: 寫失敗測試** `tests/test_rewards_state.py`：`test_defaults_when_missing`（空 db → `settings()` == `DEFAULT_SETTINGS`）；`test_corrupt_settings_fall_back`（`metadata['settings']='{bad'` → 預設）；`test_unchecked_heart_zeroes_target`（`set_settings({'heart':False})` 後 `day_targets(d) == {'heart':0,'follow':3}`）；`test_add_round_ignores_mask_but_targets_still_masked`；`test_rewards_pending_only_checked_and_undone`；`test_warning_set_and_clear`；`test_attempt_counter_increments`
- [ ] **Step 2: 執行確認失敗**：`& $py -m unittest tests.test_rewards_state -v` → FAIL（缺方法）
- [ ] **Step 3: 實作**上述介面於 `Store`；設定值寫入用 `INSERT OR REPLACE INTO metadata`，沿用 `with self.db:`
- [ ] **Step 4: 執行** `tests.test_rewards_state` 與 `tests.test_core` → 全 PASS（既有 `day_targets` 測試不得壞）
- [ ] **Step 5: Commit**（`git add civit_helper/state.py tests/test_rewards_state.py`；訊息 `feat: settings, reward markers and warnings in state`，結尾附 Co-Authored-By）

### Task 0（先做）: 只讀調查 — 產出 `docs/2026-12-05-rewards-recon.md`

> 編號 0 但排在 Task 1 前面執行；Task 3–6 依賴它。可與 Task 1 並行。

**Files:** Create `docs/2026-12-05-rewards-recon.md`

- [ ] **Step 1: 使用者前置**：確認 Chrome 已登入、generator 有未發布的圖。用 Chrome 瀏覽器工具在**新分頁**（不碰使用者既有分頁）依序只讀開啟三頁。**不點任何會送出的按鈕、不 Publish、不按 👍／Claim。**
- [ ] **Step 2: `/generate`** 記錄：Claim 按鈕的選取方式（文字比對 `Claim \d+ Buzz` 是否唯一）；佇列中每張圖 👍 按鈕的 `aria-label`／結構；已按下 vs 未按下的 DOM 差異；👍 對應的 tRPC 方法名與輸入形狀（用 `read_network_requests` 觀察，若需點擊才能看到則改以網站原始碼 `runtime/research/` 或 Civitai GitHub 原始碼佐證，並標註「未實測」）
- [ ] **Step 3: Post 建立流程** 記錄：建立貼文的網址／入口（從 generator 選圖按 Post 之後的路徑）、`Import from Generator` 對話框如何列出與選擇圖片、loading 完成後 `Publish` 按鈕可按的判斷（disabled 屬性或 class）、發布後的導向
- [ ] **Step 4: `/user/buzz-dashboard`** 記錄：預設為 Yellow；切到 Blue 的方式（分頁標籤 DOM、是否改變網址或 query、是否有對應 tRPC 可直接讀 Blue 進度）；「Ways to earn」每列的文字結構與 `x / y` 進度解析方式（列名 `For feedback given on the generator`、`By claiming it daily in the Image generator`、`For the first image post you make each day`）
- [ ] **Step 5: 在文件末尾列出「無法只讀確認、留給首次真實執行」的項目**；commit `docs: rewards DOM recon`

---

### Task 2: GUI 勾選框與警告橫幅

**Files:**
- Modify: `civit_helper/gui.py`
- Test: 手動（tkinter 不做單元測試，沿用現況）；`Store` 部分已由 Task 1 測

**Interfaces:**
- Consumes: `Store.settings()`、`Store.set_settings()`、`Store.warnings()`

- [ ] **Step 1: 在 `buttons` 上方加「每日項目」區塊**：五個 `ttk.Checkbutton`（愛心 50／追蹤 3／領取 Claim Buzz／點 👍 十張／發一篇 Post），初值取 `Store().settings()`，變更即 `set_settings`（每次開關短連線，不長持 `Store`）；執行中（`busy`）時禁用勾選框，沿用 `controls` 機制
- [ ] **Step 2: 加紅字橫幅 `warning_label`**（`foreground='#b00020'`，`wraplength=610`），放在 `detail` 下方；`refresh()` 內讀 `store.warnings()`，有內容就顯示「⚠ 」＋各訊息，無則隱藏
- [ ] **Step 3: 視窗高度** `root.geometry` 由 `800x530` 調到容納新區塊（約 `800x680`），`minsize` 同步；進度標籤維持顯示愛心／追蹤，未勾選者顯示「（未啟用）」
- [ ] **Step 4: 手動驗證**：`& $py app.py`（或雙擊 `launch.vbs`）→ 勾選狀態重開後保留；寫入一筆測試 warning（`Store().set_warning('x','測試')`）後橫幅出現、`clear_warning` 後消失；測完清掉測試資料
- [ ] **Step 5: Commit**

---

### Task 3: 擴充功能 — Dashboard 讀取（Blue）

**Files:**
- Modify: `extension/page_source.mjs`、`extension/worker.js`（`navigate` 白名單加 `/user/buzz-dashboard`、`/generate`；`dispatch` 允許新 op）
- Test: `tests/test_extension.py`（新增 `test_rewards_progress_*`，沿用該檔既有本機 fixture 做法）

**Interfaces:**
- Produces：page 命令 `rewardsProgress` → `{ok:true, result:{claim:[done,max], thumbs:[done,max], post:[done,max]}}`；任何一列找不到或 Blue 未確認 → `fail('DASHBOARD_UNREADABLE', …)`

- [ ] **Step 1: 失敗測試**：fixture 頁面分別為 (a) Blue 已選且三列齊全 → 回 `{claim:[0,25],thumbs:[0,40],post:[0,25]}`；(b) 預設 Yellow 且切換按鈕缺 → `DASHBOARD_UNREADABLE`；(c) 缺一列 → `DASHBOARD_UNREADABLE`
- [ ] **Step 2: 執行確認失敗**
- [ ] **Step 3: 實作** `rewardsProgress`：依 recon 文件切到 Blue 並**確認 Blue 為選取狀態**後才解析；以列名文字比對（不依賴順序）、`/(\d+)\s*\/\s*(\d+)/` 解析；切換只點分頁標籤，不點其他東西；`waitFor` 逾時 → `DASHBOARD_UNREADABLE`
- [ ] **Step 4: `npm.cmd run build`；執行測試 PASS**
- [ ] **Step 5: Commit**（`page_source.mjs`、`page.mjs`、`worker.js`、test）

### Task 4: 擴充功能 — Claim Buzz

**Files:** Modify `extension/page_source.mjs`、`worker.js`；Test `tests/test_extension.py`

**Interfaces:**
- Produces：page 命令 `claimBuzz` → `{ok:true,result:{clicked:boolean, found:boolean}}`；`found:false` 不視為錯誤

- [ ] **Step 1: 失敗測試**：`test_claim_buzz_clicks_unique_button`（fixture 一個 `Claim 25 Buzz` → clicked true，按鈕只被點一次）；`test_claim_buzz_absent_returns_found_false`；`test_claim_buzz_ambiguous_fails`（兩個符合 → `AMBIGUOUS`）；`test_claim_buzz_other_number`（`Claim 100 Buzz` 也認得）
- [ ] **Step 2: 失敗**
- [ ] **Step 3: 實作**：在 `/generate` 以可見按鈕文字 `/^Claim\s+\d+\s+Buzz$/i` 找，唯一才點；點前 `account()`、`windowValid()`；點擊只點一次，不重試
- [ ] **Step 4: build、測試 PASS**
- [ ] **Step 5: Commit**

### Task 5: 擴充功能 — 點 👍（最多 10 張）

**Files:** Modify `extension/page_source.mjs`、`worker.js`；Test `tests/test_extension.py`

**Interfaces:**
- Produces：page 命令 `thumbsUp` 參數 `{limit: number}` → `{ok:true,result:{clicked:number, available:number}}`（`available` ＝ 頁面上未按過的 👍 數，供警告判斷）

- [ ] **Step 1: 失敗測試**：`test_thumbs_clicks_only_unpressed`（5 張未按、3 張已按 → clicked 5，已按的未被點）；`test_thumbs_respects_limit`（12 張 limit 10 → clicked 10）；`test_thumbs_none_available`（clicked 0、available 0）；`test_thumbs_never_clicks_heart`（愛心按鈕點擊次數為 0）
- [ ] **Step 2: 失敗**
- [ ] **Step 3: 實作**：依 recon 的結構選 👍 按鈕與「已按下」判斷；逐一點擊，每次點前 `windowValid()`、點後等待該次請求回應成功才算 clicked（沿用 `fetch` 包裝與目標攔截，限定 recon 查到的 👍 mutation，輸入須符合該圖片）；任何請求不符 → 立即停止並回已點數
- [ ] **Step 4: build、測試 PASS**
- [ ] **Step 5: Commit**

### Task 6: 擴充功能 — 發 Post

**Files:** Modify `extension/page_source.mjs`、`worker.js`；Test `tests/test_extension.py`

**Interfaces:**
- Produces：page 命令 `createPost` → `{ok:true,result:{published:boolean, noImage:boolean}}`；`noImage:true` ＝ generator 沒有可選的圖（不是錯誤）。Publish 等待上限 300 秒，逾時 `fail('PUBLISH_TIMEOUT', …)`，不點擊

- [ ] **Step 1: 失敗測試**：`test_post_no_images_reports_no_image`；`test_post_waits_until_publish_enabled_then_clicks_once`（fixture 先 disabled，N 秒後 enabled，點擊次數 == 1）；`test_post_publish_never_enabled_times_out_without_click`（以縮短的測試逾時參數）；`test_post_does_not_click_publish_twice`
- [ ] **Step 2: 失敗**
- [ ] **Step 3: 實作**：照 recon 的流程（隨機選一張可用圖 → Import → 等 Publish 可按 → 點一次 Publish → 確認導向或成功回應）；`windowValid()` 於每個階段前檢查；逾時參數可由命令傳入（預設 300000）供測試縮短
- [ ] **Step 4: build、測試 PASS**
- [ ] **Step 5: Commit**

---

### Task 7: Python 端 — `BridgeSite` 方法與 `rewards.py`

**Files:**
- Modify: `civit_helper/remote_site.py`
- Create: `civit_helper/rewards.py`
- Test: `tests/test_rewards.py`（新）、`tests/test_remote_site.py`

**Interfaces:**
- Consumes：Task 1 的 `Store` 方法；Task 3–6 的 page 命令
- Produces（`BridgeSite`）：`reward_progress() -> dict | None`（`DASHBOARD_UNREADABLE` → `None`）、`claim_buzz() -> dict`、`thumbs_up(limit:int) -> dict`、`create_post() -> dict`，皆經 `self.navigate()` 到對應頁後送命令，timeout 足夠（Post 用 330 秒）
- Produces（`rewards.py`）：`run_rewards(store, site, day, now=taipei_now) -> list[str]`（回傳給人看的各項結果行）；內部 `_claim/_thumbs/_post(store, site, day) -> str`

- [ ] **Step 1: 失敗測試** `tests/test_rewards.py`（FakeSite 擴充 `reward_progress/claim_buzz/thumbs_up/create_post`）：
  - `test_nothing_checked_runs_nothing`
  - `test_claim_skipped_when_dashboard_full`
  - `test_claim_not_found_but_dashboard_zero_reports_missing_button`
  - `test_claim_success_confirmed_by_progress_increase`
  - `test_thumbs_fewer_than_ten_sets_warning_and_partial`；`test_thumbs_full_clears_warning`
  - `test_post_no_image_sets_warning_and_does_not_publish`；`test_post_success_marks_done_and_clears_warning`
  - `test_post_attempt_cap_two_per_day`
  - `test_dashboard_unreadable_falls_back_and_notes_it`
  - `test_one_reward_exception_does_not_stop_next`
  - `test_done_reward_not_repeated_same_day`
- [ ] **Step 2: 失敗**
- [ ] **Step 3: 實作** `run_rewards`：讀 `store.settings()`，依序處理勾選者；每項：先 `reward_progress()`（已滿 → `mark_reward` 並略過）、執行、再讀進度（增加 ＝ 成功；`None` 時以命令回應判定並加註「未能以 dashboard 核對」）；`thumbs` 的 `available < limit` 或 `post` 的 `noImage` → `set_warning('thumbs'|'post', '…請去生成圖片')`，成功則 `clear_warning`；每項包 try/except（`LoginRequired/VerificationRequired/帳號變更` 向上拋，其餘記錄為該項失敗）；Post 先 `add_reward_attempt`，已達 2 次就略過
- [ ] **Step 4: 執行** `tests.test_rewards tests.test_remote_site` PASS
- [ ] **Step 5: Commit**

### Task 8: 串接 `execute`／`app.py`、文件、版本與真實驗證

**Files:**
- Modify: `civit_helper/core.py`、`app.py`（`done_today` 與 `run` 流程）、`extension/manifest.json`（`0.3.0`）、`README.md`（相關段落）、`docs/CHANGELOG.md`、`TODO.md` 若有相關項目
- Test: `tests/test_core.py`

**Interfaces:**
- Consumes：`run_rewards`、`Store.rewards_pending`

- [ ] **Step 1: 失敗測試**（`tests/test_core.py`）：`test_unchecked_follow_stops_after_hearts_complete`（follow 取消勾選、heart 到 50 → `complete`，follow 0 動作）；`test_both_main_unchecked_and_rewards_pending_not_complete`；`test_main_complete_but_checked_reward_pending_is_not_done_today`（`app.py` 的 done_today 邏輯抽成可測函式 `is_done_today(store, day)`）；`test_reward_failure_does_not_change_main_status`
- [ ] **Step 2: 失敗**
- [ ] **Step 3: 實作**：
  - `execute()` 完成條件改為：主目標達成（含被歸零者）；之後呼叫 `run_rewards` 並把結果行附到 `result['message']`（狀態仍由主任務決定）；五項全未勾 → 不開 Chrome（在 `app.py` 前置判斷，記錄「未選擇任何項目」）
  - `app.py`：`done_today = 主目標完成 且 store.rewards_pending(day) == [] 且無 pending`
  - 版本 `0.3.0`；README「首次設定／進度與故障恢復」補每日項目、警告橫幅、更新後需重新載入擴充功能；CHANGELOG 記錄
- [ ] **Step 4: 完整測試**：`& $py -m unittest discover -s tests -v` 全 PASS（若 `tests/test_extension.py` 因 Chrome 環境無法跑，明列「未實測」）
- [ ] **Step 5: 真實驗證（需使用者在 `chrome://extensions` 重新載入 0.3.0）**：先 `app.py inspect` 只讀；再依序單獨勾選 Claim → 👍 → Post 各跑一次手動執行，每次核對 Dashboard Blue 進度、`runtime/執行紀錄.txt`、無圖時橫幅出現。Claim 若當日已領就記錄「未實測，待按鈕出現」。結果寫進 CHANGELOG（run_id 與進度證據）
- [ ] **Step 6: Commit**（只暫存本次差異）
