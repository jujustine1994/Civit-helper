// Popup text per language. The tool writes the chosen language into local-config.json (Settings in the desktop window).
const TEXT = {
  zh_tw: {open: '開啟 Civit Helper', connect: '連線診斷／立即連接', reading: '正在讀取診斷狀態…',
    note: '這兩個按鈕都不會按愛心、追蹤或開啟圖片。擴充功能只操作自己建立的 Civitai 分頁；排程前會顯示3分鐘倒數。',
    version: v => `已載入版本 ${v}`, testing: '正在測試本機連線…', noConfig: '無法讀取本機配對設定。',
    denied: '本機配對驗證被拒絕，請把這段診斷文字交給維護者。', httpStatus: n => `本機工具回覆 HTTP ${n}。`,
    connected: '本機連線及擴充功能背景程式正常，請回Windows工具查看診斷結果。',
    idle: '目前沒有執行中的工作（屬正常）。要測連線，請在 Windows 工具按「連線診斷」後再按這裡。',
    noWorker: '本機連線正常，但擴充功能背景程式沒有回應；請查看卡片的Service Worker錯誤。',
    opening: '正在開啟…', focused: '工具視窗已經開著，已切到前面。', opened: '已開啟 Civit Helper 視窗。',
    openFailed: '開啟失敗，請直接雙擊專案資料夾的 launch.vbs。',
    notInstalled: '尚未安裝開啟功能：請執行一次 install_native_host.ps1，或直接雙擊 launch.vbs。'},
  zh_cn: {open: '打开 Civit Helper', connect: '连接诊断／立即连接', reading: '正在读取诊断状态…',
    note: '这两个按钮都不会点爱心、关注或打开图片。扩展只操作自己创建的 Civitai 标签页；计划执行前会显示 3 分钟倒计时。',
    version: v => `已加载版本 ${v}`, testing: '正在测试本机连接…', noConfig: '无法读取本机配对设置。',
    denied: '本机配对验证被拒绝，请把这段诊断文字交给维护者。', httpStatus: n => `本机工具返回 HTTP ${n}。`,
    connected: '本机连接及扩展后台程序正常，请回 Windows 工具查看诊断结果。',
    idle: '目前没有执行中的任务（属正常）。要测试连接，请在 Windows 工具按「连接诊断」后再按这里。',
    noWorker: '本机连接正常，但扩展后台程序没有响应；请查看卡片的 Service Worker 错误。',
    opening: '正在打开…', focused: '工具窗口已经开着，已切到前面。', opened: '已打开 Civit Helper 窗口。',
    openFailed: '打开失败，请直接双击项目文件夹的 launch.vbs。',
    notInstalled: '尚未安装打开功能：请执行一次 install_native_host.ps1，或直接双击 launch.vbs。'},
  en: {open: 'Open Civit Helper', connect: 'Connection check / connect now', reading: 'Reading the diagnostic state…',
    note: 'Neither button hearts, follows or opens images. The extension only works in the Civitai tabs it created; a 3-minute countdown shows before a scheduled run.',
    version: v => `Loaded version ${v}`, testing: 'Testing the local connection…', noConfig: 'Cannot read the local pairing config.',
    denied: 'The local pairing check was rejected. Please give this diagnostic text to the maintainer.',
    httpStatus: n => `The local tool replied HTTP ${n}.`,
    connected: 'The local connection and the extension background worker are fine. Check the diagnostic result in the Windows tool.',
    idle: 'No task is running right now (this is normal). To test the connection, press "Connection check" in the Windows tool, then press here.',
    noWorker: 'The local connection is fine, but the extension background worker did not respond. Check the Service Worker error on its card.',
    opening: 'Opening…', focused: 'The tool window is already open and was brought to the front.', opened: 'Opened the Civit Helper window.',
    openFailed: 'Could not open it. Double-click launch.vbs in the project folder instead.',
    notInstalled: 'The open feature is not installed: run install_native_host.ps1 once, or double-click launch.vbs.'},
  ja: {open: 'Civit Helper を開く', connect: '接続診断／今すぐ接続', reading: '診断状態を読み込み中…',
    note: 'どちらのボタンもハート・フォロー・画像表示は行いません。拡張機能は自分で作成した Civitai のタブだけを操作します。スケジュール実行の前に 3 分のカウントダウンが表示されます。',
    version: v => `読み込み済みバージョン ${v}`, testing: 'ローカル接続をテスト中…', noConfig: 'ローカルのペアリング設定を読み込めません。',
    denied: 'ローカルのペアリング認証が拒否されました。この診断テキストをメンテナーに渡してください。',
    httpStatus: n => `ローカルのツールが HTTP ${n} を返しました。`,
    connected: 'ローカル接続と拡張機能のバックグラウンド処理は正常です。診断結果は Windows ツールで確認してください。',
    idle: '現在実行中の処理はありません（正常です）。接続をテストするには、Windows ツールで「接続診断」を押してからここを押してください。',
    noWorker: 'ローカル接続は正常ですが、拡張機能のバックグラウンド処理が応答しません。カードの Service Worker のエラーを確認してください。',
    opening: '開いています…', focused: 'ツールのウィンドウはすでに開いており、前面に移動しました。', opened: 'Civit Helper のウィンドウを開きました。',
    openFailed: '開けませんでした。プロジェクトフォルダーの launch.vbs をダブルクリックしてください。',
    notInstalled: '開く機能が未インストールです。install_native_host.ps1 を一度実行するか、launch.vbs をダブルクリックしてください。'},
};
let T = TEXT.zh_tw;
async function loadLanguage() {
  try {
    const response = await fetch(chrome.runtime.getURL('local-config.json'), {cache: 'no-store'});
    const config = await response.json();
    if (TEXT[config.language]) T = TEXT[config.language];
  } catch { /* keep the default language */ }
}

const status = document.getElementById('status');
const details = document.getElementById('details');
const version = chrome.runtime.getManifest().version;

async function probe() {
  document.getElementById('version').textContent = T.version(version);
  const report = {version, checkedAt: new Date().toISOString(), websiteActions: false};
  status.textContent = T.testing;
  let stage = 'config';
  try {
    const response = await fetch(chrome.runtime.getURL('local-config.json'), {cache: 'no-store'});
    if (!response.ok) throw new Error(T.noConfig);
    const config = await response.json();
    stage = 'connect';
    const health = await fetch(`http://127.0.0.1:${config.port}/health`, {
      headers: {'X-Civit-Helper-Token': config.token,
        'X-Civit-Helper-Origin': chrome.runtime.getURL('').replace(/\/$/, '')},
      signal: AbortSignal.timeout(5000)});
    report.httpStatus = health.status;
    if (!health.ok) throw new Error(health.status === 403 ? T.denied : T.httpStatus(health.status));
    stage = 'worker';
    await chrome.runtime.sendMessage({type: 'connect'});
    report.state = 'connected';
    report.message = T.connected;
  } catch (error) {
    report.state = 'error';
    report.stage = stage;
    // The local tool only listens while a job or diagnostic runs; idle is the normal state.
    report.message = error instanceof TypeError ? T.idle
      : stage === 'worker' ? T.noWorker : error.message;
  }
  const stored = await chrome.storage.local.get('connectionStatus');
  report.background = stored.connectionStatus || null;
  status.textContent = report.message;
  details.value = JSON.stringify(report, null, 2);
}
document.getElementById('connect').addEventListener('click', probe);

// Native Messaging host (install_native_host.ps1) opens the desktop window; it never starts a task.
const openStatus = document.getElementById('openStatus');
document.getElementById('open').addEventListener('click', async () => {
  openStatus.textContent = T.opening;
  try {
    const reply = await chrome.runtime.sendNativeMessage('com.cth.civit_helper', {action: 'open'});
    openStatus.textContent = reply?.ok
      ? (reply.result === 'focused' ? T.focused : T.opened)
      : T.openFailed;
  } catch {
    openStatus.textContent = T.notInstalled;
  }
});
loadLanguage().then(() => {
  document.getElementById('open').textContent = T.open;
  document.getElementById('connect').textContent = T.connect;
  document.getElementById('status').textContent = T.reading;
  document.getElementById('note').textContent = T.note;
  probe();
});
