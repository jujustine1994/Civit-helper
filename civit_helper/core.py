import logging
import random
import time

from .state import TAIPEI, taipei_now


class RunWindowExpired(RuntimeError):
    """Raised only before sending a write, so its pending intent can be cleared."""


def automatic_allowed(now):
    if now.tzinfo is not None:
        now = now.astimezone(TAIPEI)
    # Includes the 3-minute notice, but never allows daytime catch-up.
    return now.hour == 4 and now.minute < 5


def is_done_today(store, day):
    """Heart/follow goals met (unchecked items count as met), nothing pending, every checked reward done."""
    return (not store.pending()
            and all(store.progress(day)[k] >= n for k, n in store.day_targets(day).items())
            and not store.rewards_pending(day))


def nothing_selected(store):
    return not any(store.settings().values())


def execute(store, site, *, now=taipei_now, seconds=1200):
    day = now().date().isoformat()
    targets = store.day_targets(day)
    deadline = time.monotonic() + seconds
    account = str(site.account())
    store.bind(account)

    def result(status, message):
        return {'status': status, 'message': message, 'progress': store.progress(day)}

    def expired():
        return now().date().isoformat() != day or time.monotonic() >= deadline

    site.before_write = lambda: not expired()
    site.work_day = day
    site.write_expires_at = int((time.time() + max(0, min(deadline, getattr(site, 'deadline', deadline)) - time.monotonic())) * 1000)

    for original_day, kind, target in store.pending():
        if expired():
            return result('partial', '已達時間上限或跨日，保留進度等待補跑。')
        state = site.state(kind, target)
        if state is True:
            store.confirm(original_day, kind, target)
        elif state is False:
            store.discard_pending(kind, target)
        else:
            return result('unconfirmed', '有操作結果無法確認，已停止，避免重複點擊。')

    if all(store.progress(day)[k] >= n for k, n in targets.items()):
        return result('complete', '當日任務已完成。')

    checked = {'heart': set(), 'follow': set()}
    for batch in site.candidates():
        random.shuffle(batch)
        for candidate in batch:
            for kind, key in [('heart', 'image'), ('follow', 'author')]:
                if expired():
                    return result('partial', '已達時間上限或跨日，保留進度等待補跑。')
                target = str(candidate.get(key) or '')
                if (not target or store.progress(day)[kind] >= targets[kind]
                        or target in checked[kind] or store.seen(kind, target)
                        or (kind == 'follow' and target == account)):
                    continue
                checked[kind].add(target)
                before = site.state(kind, target)
                if before is True:
                    continue
                if before is not False:
                    return result('unconfirmed', '無法辨識操作前狀態，已停止。')
                if expired():
                    return result('partial', '已達時間上限或跨日，保留進度等待補跑。')
                store.prepare(day, kind, target)
                try:
                    site.apply(kind, target)
                except RunWindowExpired:
                    store.discard_pending(kind, target)
                    return result('partial', '點擊前已跨日或達時間上限，未送出操作，等待補跑。')
                after = site.state(kind, target)
                if after is not True:
                    return result('unconfirmed', '網站尚未確認成功，保留操作供下次核對。')
                store.confirm(day, kind, target)
                logging.info('progress %s', store.progress(day))
            if all(store.progress(day)[k] >= n for k, n in targets.items()):
                return result('complete', f'愛心 {targets["heart"]}/{targets["heart"]}、追蹤 {targets["follow"]}/{targets["follow"]}，當日任務已完成。')
    return result('stalled', '搜尋流程停滯或來源已用盡，任務未完成，稍後將重試。')
