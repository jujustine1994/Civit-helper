"""Human-readable run history for the GUI; civit.log stays the technical log for AI/debugging."""
from datetime import datetime

REWARD_MARK = '｜獎勵：'
SOURCES = {'scheduled': '排程', 'manual': '手動'}
RESULTS = {'complete': '✅ 完成', 'partial': '⚠️ 部分完成', 'stalled': '⚠️ 部分完成', 'unconfirmed': '⚠️ 待確認',
           'cancelled': '⏹ 已取消', 'waiting': '⏹ 未到時間', 'interrupted': '⚠️ 中斷', 'running': '▶ 執行中',
           'login_required': '❌ 需要登入', 'verification_required': '❌ 需要人工驗證', 'error': '❌ 失敗'}


def duration(started, ended):
    if not ended:
        return '—'
    seconds = int((datetime.fromisoformat(ended) - datetime.fromisoformat(started)).total_seconds())
    return f'{seconds // 60}分{seconds % 60:02d}秒' if seconds >= 60 else f'{seconds}秒'


def last_run_line(run):
    """One-line summary of the latest run for the GUI cover; needs only started/ended/source/status."""
    if not run:
        return ''
    when = run['started'][5:16].replace('T', ' ')
    source = run['source'].split('/')[0]  # the runs table stores e.g. 'scheduled/run'
    result = RESULTS.get(run['status'], run['status'])
    return f"上次執行：{when} · {SOURCES.get(source, source)} · {result} · 耗時 {duration(run['started'], run['ended'])}"


def row_fields(run):
    total = run['day_total']
    return {
        'time': run['started'][:16].replace('T', ' '),
        'source': SOURCES.get(run['source'], run['source']),
        'result': RESULTS.get(run['status'], run['status']),
        'heart': f"+{run['added']['heart']}",
        'follow': f"+{run['added']['follow']}",
        # Plain counts: a later extra round raises the goal, which would make old rows read 50/100.
        'day': f"{total['heart']}、{total['follow']}",
        'duration': duration(run['started'], run['ended']),
        # Success needs no explanation; failures keep the reason the tool recorded.
        'note': run['message'].split(REWARD_MARK, 1)[1] if run['status'] == 'complete' and REWARD_MARK in run['message']
                else '' if run['status'] == 'complete' else run['message'].replace(REWARD_MARK, '；獎勵：'),
    }
