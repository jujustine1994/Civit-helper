"""Optional daily Blue Buzz rewards, run after the heart/follow task.

Each reward is independent: a failure is reported as a line of text and never changes the
main task's result. Success is judged from the Buzz Dashboard progress whenever it can be read.
"""
import logging

from .core import RunWindowExpired
from .site import SiteError, LoginRequired, VerificationRequired

THUMBS_TARGET = 10
POST_ATTEMPTS_PER_DAY = 2
LABELS = {'claim': 'Claim Buzz', 'thumbs': '點 👍', 'post': '發 Post'}
NO_DASHBOARD = '（未能以 dashboard 核對）'


def _base(progress, key):
    return progress[key][0] if progress else 0


def _claim(store, site, day):
    before = site.reward_progress()
    if before and before['claim'][0] >= before['claim'][1]:
        store.mark_reward(day, 'claim')
        return f'Claim Buzz：今天已領過（{before["claim"][0]}/{before["claim"][1]}）'
    result = site.claim_buzz()
    if not result.get('found'):
        if before is None:
            store.mark_reward(day, 'claim')
            return f'Claim Buzz：沒有可領的按鈕，視為已領{NO_DASHBOARD}'
        return 'Claim Buzz：dashboard 顯示尚未領取，但找不到按鈕，未完成'
    after = site.reward_progress()
    if after is None:
        store.mark_reward(day, 'claim')
        return f'Claim Buzz：已點擊{NO_DASHBOARD}'
    if after['claim'][0] > _base(before, 'claim'):
        store.mark_reward(day, 'claim')
        return f'Claim Buzz：已領取（{after["claim"][0]}/{after["claim"][1]}）'
    return 'Claim Buzz：已點擊但 dashboard 未增加，未計為完成'


def _thumbs(store, site, day):
    before = site.reward_progress()
    per = (before['thumbs'][1] // THUMBS_TARGET) if before and before['thumbs'][1] else 4
    already = (before['thumbs'][0] // per) if before else 0
    if already >= THUMBS_TARGET:
        store.mark_reward(day, 'thumbs')
        store.clear_warning('thumbs')
        return f'👍：今天已完成（{already}/{THUMBS_TARGET}）'
    result = site.thumbs_up(THUMBS_TARGET - already)
    clicked = result.get('clicked', 0)
    total = already + clicked
    note = ''
    after = site.reward_progress()
    if clicked and after is not None and after['thumbs'][0] <= _base(before, 'thumbs'):
        note = '，但 dashboard 未增加'
    elif after is None:
        note = NO_DASHBOARD
    if result.get('stopped'):
        note += '（網站未確認其中一次，已停止）'
    if total >= THUMBS_TARGET:
        store.mark_reward(day, 'thumbs')
        store.clear_warning('thumbs')
        return f'👍：新增 {clicked} 張，今天共 {total}/{THUMBS_TARGET}{note}'
    if not result.get('stopped'):
        store.set_warning('thumbs', f'👍 今天只按到 {total}/{THUMBS_TARGET} 張：generator 可按的圖不足，請去生成圖片')
    return f'👍：新增 {clicked} 張，今天共 {total}/{THUMBS_TARGET}（未達 10 張）{note}'


def _post(store, site, day):
    before = site.reward_progress()
    if before and before['post'][0] >= before['post'][1]:
        store.mark_reward(day, 'post')
        store.clear_warning('post')
        return f'Post：今天已發過（{before["post"][0]}/{before["post"][1]}）'
    try:
        result = site.create_post()
    except Exception:
        store.add_reward_attempt(day, 'post')  # a post may already exist; never loop on it
        raise
    if result['noImage']:
        store.set_warning('post', '沒有可發布的圖片，Post 未發布：請去 generator 生成圖片')
        return 'Post：generator 裡沒有可發布的圖片，未發布，請去生成圖片'
    store.add_reward_attempt(day, 'post')
    state = result['state']
    after = site.reward_progress()
    if after is not None:
        if after['post'][0] > _base(before, 'post') or after['post'][0] >= after['post'][1]:
            store.mark_reward(day, 'post')
            store.clear_warning('post')
            return f'Post：已發布（{after["post"][0]}/{after["post"][1]}）'
        if state == 'published':
            store.mark_reward(day, 'post')  # published; the dashboard may simply lag
            return 'Post：已發布，但 dashboard 尚未顯示獎勵'
        return f'Post：未能確認發布成功（{state}），dashboard 未增加'
    if state == 'published':
        store.mark_reward(day, 'post')
        store.clear_warning('post')
        return f'Post：已發布{NO_DASHBOARD}'
    return f'Post：未能確認發布成功（{state}）{NO_DASHBOARD}'


HANDLERS = {'claim': _claim, 'thumbs': _thumbs, 'post': _post}


def run_rewards(store, site, day):
    """Run the enabled, not-yet-done rewards; returns one human-readable line per reward."""
    lines = []
    for name in store.rewards_pending(day):
        if name == 'post' and store.reward_attempts(day, 'post') >= POST_ATTEMPTS_PER_DAY:
            lines.append(f'Post：今天已嘗試 {POST_ATTEMPTS_PER_DAY} 次，不再重試，請到網站確認')
            continue
        try:
            lines.append(HANDLERS[name](store, site, day))
        except (LoginRequired, VerificationRequired, RunWindowExpired):
            raise
        except SiteError as exc:
            if getattr(exc.__cause__, 'code', None) == 'ACCOUNT_CHANGED':
                raise
            logging.warning('reward %s failed: %s', name, exc)
            lines.append(f'{LABELS[name]}失敗：{exc}')
        except Exception as exc:  # noqa: BLE001 - one reward must not stop the next
            logging.warning('reward %s failed: %s', name, type(exc).__name__)
            lines.append(f'{LABELS[name]}失敗（{type(exc).__name__}）')
    return lines
