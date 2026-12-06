const status = document.getElementById('status');
const details = document.getElementById('details');
const version = chrome.runtime.getManifest().version;
document.getElementById('version').textContent = `已載入版本 ${version}`;

async function probe() {
  const report = {version, checkedAt: new Date().toISOString(), websiteActions: false};
  status.textContent = '正在測試本機連線…';
  let stage = 'config';
  try {
    const response = await fetch(chrome.runtime.getURL('local-config.json'), {cache: 'no-store'});
    if (!response.ok) throw new Error('無法讀取本機配對設定。');
    const config = await response.json();
    stage = 'connect';
    const health = await fetch(`http://127.0.0.1:${config.port}/health`, {
      headers: {'X-Civit-Helper-Token': config.token,
        'X-Civit-Helper-Origin': chrome.runtime.getURL('').replace(/\/$/, '')},
      signal: AbortSignal.timeout(5000)});
    report.httpStatus = health.status;
    if (!health.ok) throw new Error(health.status === 403 ? '本機配對驗證被拒絕，請把這段診斷文字交給維護者。' : `本機工具回覆 HTTP ${health.status}。`);
    stage = 'worker';
    await chrome.runtime.sendMessage({type: 'connect'});
    report.state = 'connected';
    report.message = '本機連線及擴充功能背景程式正常，請回Windows工具查看診斷結果。';
  } catch (error) {
    report.state = 'error';
    report.stage = stage;
    // The local tool only listens while a job or diagnostic runs; idle is the normal state.
    report.message = error instanceof TypeError ? '目前沒有執行中的工作（屬正常）。要測連線，請在 Windows 工具按「連線診斷」後再按這裡。'
      : stage === 'worker' ? '本機連線正常，但擴充功能背景程式沒有回應；請查看卡片的Service Worker錯誤。' : error.message;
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
  openStatus.textContent = '正在開啟…';
  try {
    const reply = await chrome.runtime.sendNativeMessage('com.cth.civit_helper', {action: 'open'});
    openStatus.textContent = reply?.ok
      ? (reply.result === 'focused' ? '工具視窗已經開著，已切到前面。' : '已開啟 Civit Helper 視窗。')
      : '開啟失敗，請直接雙擊專案資料夾的 launch.vbs。';
  } catch {
    openStatus.textContent = '尚未安裝開啟功能：請執行一次 install_native_host.ps1，或直接雙擊 launch.vbs。';
  }
});
probe();
