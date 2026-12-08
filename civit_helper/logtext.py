"""Technical log text; always the base language (zh-TW), never translated.

Kept apart from the UI strings so the log stays readable for maintainers whatever
language the interface uses.
"""

LOG = {
    'search_stalled': '所有搜尋來源停滯或達本次搜尋上限，等待下次補跑。',
    'close_unconfirmed': '未能確認工具最小化視窗已關閉；未操作日常其他視窗。',
    'button_missing_retry': '找不到操作入口，重新整理頁面重試（第 %s 次）',
    'dashboard_unreadable': 'dashboard 讀不到 Blue 進度（第 %s 次）',
    'publish_waiting': 'Publish 尚未可按：%s',
    'schedule_description': 'Civit Helper：僅每天台灣時間 04:00；錯過不自動補跑。',
    'schedule_sid_missing': '無法取得目前 Windows 使用者 SID。',
}
