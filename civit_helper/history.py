"""Human-readable run history for the GUI; civit.log stays the technical log for AI/debugging."""
from datetime import datetime

from .i18n import msg, render, t

REWARD_MARK = msg('run.reward_mark')
LEGACY_REWARD_MARK = '｜獎勵：'  # runs recorded before messages were stored as tokens
SOURCES = ('scheduled', 'manual')
RESULTS = ('complete', 'partial', 'stalled', 'unconfirmed', 'cancelled', 'waiting', 'interrupted', 'running',
           'login_required', 'verification_required', 'error')


def source_text(source):
    return t('hist.source.' + source) if source in SOURCES else source


def result_text(status):
    return t('hist.result.' + status) if status in RESULTS else status


def duration(started, ended):
    if not ended:
        return '—'
    seconds = int((datetime.fromisoformat(ended) - datetime.fromisoformat(started)).total_seconds())
    return t('hist.min_sec', m=seconds // 60, s=f'{seconds % 60:02d}') if seconds >= 60 else t('hist.sec', s=seconds)


def last_run_line(run):
    """One-line summary of the latest run for the GUI cover; needs only started/ended/source/status."""
    if not run:
        return ''
    when = run['started'][5:16].replace('T', ' ')
    source = run['source'].split('/')[0]  # the runs table stores e.g. 'scheduled/run'
    return t('hist.last_run', when=when, source=source_text(source), result=result_text(run['status']),
             duration=duration(run['started'], run['ended']))


def _note(run):
    message = render(run['message'].replace(LEGACY_REWARD_MARK, REWARD_MARK))
    marker = render(REWARD_MARK)
    if run['status'] == 'complete':
        # Success needs no explanation; keep only the rewards part.
        return message.split(marker, 1)[1] if marker in message else ''
    return message.replace(marker, t('hist.reward_join'))


def row_fields(run):
    total = run['day_total']
    return {
        'time': run['started'][:16].replace('T', ' '),
        'source': source_text(run['source']),
        'result': result_text(run['status']),
        'heart': f"+{run['added']['heart']}",
        'follow': f"+{run['added']['follow']}",
        # Plain counts: a later extra round raises the goal, which would make old rows read 50/100.
        'day': t('hist.day', heart=total['heart'], follow=total['follow']),
        'duration': duration(run['started'], run['ended']),
        'note': _note(run),
    }
