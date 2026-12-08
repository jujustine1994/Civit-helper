"""Optional daily Blue Buzz rewards, run after the heart/follow task.

Each reward is independent: a failure is reported as a line of text and never changes the
main task's result. Success is judged from the Buzz Dashboard progress whenever it can be read.
"""
import logging

from .core import RunWindowExpired
from .i18n import msg, render
from .site import SiteError, LoginRequired, VerificationRequired

THUMBS_TARGET = 10
POST_ATTEMPTS_PER_DAY = 2
LABELS = {'claim': msg('rewards.label.claim'), 'thumbs': msg('rewards.label.thumbs'), 'post': msg('rewards.label.post')}
NO_DASHBOARD = msg('rewards.no_dashboard')


def _base(progress, key):
    return progress[key][0] if progress else 0


def _claim(store, site, day):
    before = site.reward_progress()
    if before and before['claim'][0] >= before['claim'][1]:
        store.mark_reward(day, 'claim')
        return msg('rewards.claim_already', done=before["claim"][0], goal=before["claim"][1])
    result = site.claim_buzz()
    if not result.get('found'):
        if before is None:
            store.mark_reward(day, 'claim')
            return msg('rewards.claim_no_button', note=NO_DASHBOARD)
        return msg('rewards.claim_not_found')
    after = site.reward_progress()
    if after is None:
        store.mark_reward(day, 'claim')
        return msg('rewards.claim_clicked', note=NO_DASHBOARD)
    if after['claim'][0] > _base(before, 'claim'):
        store.mark_reward(day, 'claim')
        return msg('rewards.claim_done', done=after["claim"][0], goal=after["claim"][1])
    return msg('rewards.claim_no_increase')


def _thumbs(store, site, day):
    before = site.reward_progress()
    per = (before['thumbs'][1] // THUMBS_TARGET) if before and before['thumbs'][1] else 4
    already = (before['thumbs'][0] // per) if before else 0
    if already >= THUMBS_TARGET:
        store.mark_reward(day, 'thumbs')
        store.clear_warning('thumbs')
        return msg('rewards.thumbs_already', done=already, target=THUMBS_TARGET)
    result = site.thumbs_up(THUMBS_TARGET - already)
    clicked = result.get('clicked', 0)
    total = already + clicked
    note = ''
    after = site.reward_progress()
    if clicked and after is not None and after['thumbs'][0] <= _base(before, 'thumbs'):
        note = msg('rewards.note_no_increase')
    elif after is None:
        note = NO_DASHBOARD
    if result.get('stopped'):
        note += msg('rewards.note_stopped')
    if total >= THUMBS_TARGET:
        store.mark_reward(day, 'thumbs')
        store.clear_warning('thumbs')
        return msg('rewards.thumbs_added', clicked=clicked, total=total, target=THUMBS_TARGET, note=note)
    if not result.get('stopped'):
        store.set_warning('thumbs', msg('warning.thumbs', total=total, target=THUMBS_TARGET))
    return msg('rewards.thumbs_short', clicked=clicked, total=total, target=THUMBS_TARGET, note=note)


def _post(store, site, day):
    before = site.reward_progress()
    if before and before['post'][0] >= before['post'][1]:
        store.mark_reward(day, 'post')
        store.clear_warning('post')
        return msg('rewards.post_already', done=before["post"][0], goal=before["post"][1])
    try:
        result = site.create_post()
    except Exception:
        store.add_reward_attempt(day, 'post')  # a post may already exist; never loop on it
        raise
    if result['noImage']:
        store.set_warning('post', msg('warning.post_no_image'))
        return msg('rewards.post_no_image')
    store.add_reward_attempt(day, 'post')
    state = result['state']
    after = site.reward_progress()
    if after is not None:
        if after['post'][0] > _base(before, 'post') or after['post'][0] >= after['post'][1]:
            store.mark_reward(day, 'post')
            store.clear_warning('post')
            return msg('rewards.post_done', done=after["post"][0], goal=after["post"][1])
        if state == 'published':
            store.mark_reward(day, 'post')  # published; the dashboard may simply lag
            return msg('rewards.post_lag')
        return msg('rewards.post_unconfirmed_dash', state=state)
    if state == 'published':
        store.mark_reward(day, 'post')
        store.clear_warning('post')
        return msg('rewards.post_published', note=NO_DASHBOARD)
    return msg('rewards.post_unconfirmed', state=state, note=NO_DASHBOARD)


HANDLERS = {'claim': _claim, 'thumbs': _thumbs, 'post': _post}


def run_rewards(store, site, day):
    """Run the enabled, not-yet-done rewards; returns one human-readable line per reward."""
    lines = []
    for name in store.rewards_pending(day):
        if name == 'post' and store.reward_attempts(day, 'post') >= POST_ATTEMPTS_PER_DAY:
            lines.append(msg('rewards.post_attempts', count=POST_ATTEMPTS_PER_DAY))
            continue
        try:
            lines.append(HANDLERS[name](store, site, day))
        except (LoginRequired, VerificationRequired, RunWindowExpired):
            raise
        except SiteError as exc:
            if getattr(exc.__cause__, 'code', None) == 'ACCOUNT_CHANGED':
                raise
            logging.warning('reward %s failed: %s', name, render(str(exc), 'zh_tw'))
            lines.append(msg('rewards.failed_site', name=LABELS[name], reason=str(exc)))
        except Exception as exc:  # noqa: BLE001 - one reward must not stop the next
            logging.warning('reward %s failed: %s', name, type(exc).__name__)
            lines.append(msg('rewards.failed_type', name=LABELS[name], kind=type(exc).__name__))
    return lines
