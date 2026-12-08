import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from civit_helper.bridge import BridgeError
from civit_helper.i18n import render
from civit_helper.remote_site import BridgeSite
from civit_helper.rewards import run_rewards
from civit_helper.site import SiteError, LoginRequired
from civit_helper.state import Store

DAY = '2026-12-05'


class FakeSite:
    """Dashboard-aware fake: rewards change the progress it reports, like the real site."""

    def __init__(self):
        self.progress = {'claim': [0, 25], 'thumbs': [0, 40], 'post': [0, 25]}
        self.dashboard_readable = True
        self.claim_button = True
        self.available_likes = 20
        self.post_images = True
        self.post_state = 'published'
        self.calls = []

    def reward_progress(self):
        self.calls.append('progress')
        if not self.dashboard_readable:
            return None
        return {k: tuple(v) for k, v in self.progress.items()}

    def claim_buzz(self):
        self.calls.append('claim')
        if not self.claim_button:
            return {'found': False, 'clicked': False}
        self.progress['claim'][0] = 25
        return {'found': True, 'clicked': True}

    def thumbs_up(self, limit):
        self.calls.append(('thumbs', limit))
        clicked = min(limit, self.available_likes)
        self.progress['thumbs'][0] += clicked * 4
        return {'clicked': clicked, 'available': clicked}

    def create_post(self):
        self.calls.append('post')
        if not self.post_images:
            return {'noImage': True, 'state': None}
        if self.post_state == 'published':
            self.progress['post'][0] = 25
        return {'noImage': False, 'state': self.post_state}


class RewardsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = Store(Path(self.tmp.name) / 'state.db')
        self.addCleanup(self.store.close)
        self.site = FakeSite()

    def run_rewards(self):
        return run_rewards(self.store, self.site, DAY)

    def test_nothing_checked_runs_nothing(self):
        self.assertEqual(self.run_rewards(), [])
        self.assertEqual(self.site.calls, [])

    def test_claim_skipped_when_dashboard_full(self):
        self.store.set_settings({'claim': True})
        self.site.progress['claim'] = [25, 25]
        lines = self.run_rewards()
        self.assertNotIn('claim', self.site.calls)
        self.assertTrue(self.store.reward_done(DAY, 'claim'))
        self.assertIn('Claim', render(lines[0]))

    def test_claim_not_found_but_dashboard_zero_reports_missing_button(self):
        self.store.set_settings({'claim': True})
        self.site.claim_button = False
        lines = self.run_rewards()
        self.assertIn('找不到按鈕', render(lines[0]))
        self.assertFalse(self.store.reward_done(DAY, 'claim'))

    def test_claim_success_confirmed_by_progress_increase(self):
        self.store.set_settings({'claim': True})
        lines = self.run_rewards()
        self.assertIn('25/25', render(lines[0]))
        self.assertTrue(self.store.reward_done(DAY, 'claim'))

    def test_claim_clicked_but_progress_unchanged_is_not_done(self):
        self.store.set_settings({'claim': True})
        self.site.claim_buzz = lambda: {'found': True, 'clicked': True}
        lines = self.run_rewards()
        self.assertIn('dashboard 未增加', render(lines[0]))
        self.assertFalse(self.store.reward_done(DAY, 'claim'))

    def test_thumbs_fewer_than_ten_sets_warning_and_stays_pending(self):
        self.store.set_settings({'thumbs': True})
        self.site.available_likes = 6
        lines = self.run_rewards()
        self.assertIn('thumbs', self.store.warnings())
        self.assertIn('生成圖片', render(self.store.warnings()['thumbs']))
        self.assertFalse(self.store.reward_done(DAY, 'thumbs'))
        self.assertIn('6', render(lines[0]))

    def test_thumbs_full_clears_warning_and_counts_existing_likes(self):
        self.store.set_settings({'thumbs': True})
        self.store.set_warning('thumbs', 'old')
        self.site.progress['thumbs'] = [4, 40]  # the user already liked one by hand
        self.run_rewards()
        self.assertIn(('thumbs', 9), self.site.calls)
        self.assertEqual(self.store.warnings(), {})
        self.assertTrue(self.store.reward_done(DAY, 'thumbs'))

    def test_post_no_image_sets_warning_and_is_not_done(self):
        self.store.set_settings({'post': True})
        self.site.post_images = False
        lines = self.run_rewards()
        self.assertIn('post', self.store.warnings())
        self.assertFalse(self.store.reward_done(DAY, 'post'))
        self.assertEqual(self.store.reward_attempts(DAY, 'post'), 0)
        self.assertIn('未發布', render(lines[0]))

    def test_post_success_marks_done_and_clears_warning(self):
        self.store.set_settings({'post': True})
        self.store.set_warning('post', 'old')
        self.run_rewards()
        self.assertTrue(self.store.reward_done(DAY, 'post'))
        self.assertEqual(self.store.warnings(), {})

    def test_post_attempt_cap_two_per_day(self):
        self.store.set_settings({'post': True})
        self.site.post_state = 'timeout'
        self.run_rewards()
        self.run_rewards()
        self.site.calls.clear()
        lines = self.run_rewards()
        self.assertNotIn('post', self.site.calls)
        self.assertEqual(self.store.reward_attempts(DAY, 'post'), 2)
        self.assertIn('2 次', render(lines[0]))

    def test_post_skipped_when_dashboard_shows_done(self):
        self.store.set_settings({'post': True})
        self.site.progress['post'] = [25, 25]
        self.run_rewards()
        self.assertNotIn('post', self.site.calls)
        self.assertTrue(self.store.reward_done(DAY, 'post'))

    def test_dashboard_unreadable_falls_back_and_notes_it(self):
        self.store.set_settings({'claim': True})
        self.site.dashboard_readable = False
        lines = self.run_rewards()
        self.assertIn('未能以 dashboard 核對', render(lines[0]))
        self.assertTrue(self.store.reward_done(DAY, 'claim'))

    def test_one_reward_exception_does_not_stop_next(self):
        self.store.set_settings({'claim': True, 'thumbs': True})
        def boom():
            raise SiteError('網站資料讀取失敗')
        self.site.claim_buzz = boom
        lines = self.run_rewards()
        self.assertEqual(len(lines), 2)
        self.assertIn('失敗', render(lines[0]))
        self.assertTrue(self.store.reward_done(DAY, 'thumbs'))

    def test_login_required_is_not_swallowed(self):
        self.store.set_settings({'claim': True})
        def boom():
            raise LoginRequired('請先登入')
        self.site.claim_buzz = boom
        with self.assertRaises(LoginRequired):
            self.run_rewards()

    def test_account_change_is_not_swallowed(self):
        self.store.set_settings({'claim': True})
        def boom():
            error = SiteError('帳號已變更')
            error.__cause__ = type('E', (Exception,), {'code': 'ACCOUNT_CHANGED'})()
            raise error
        self.site.claim_buzz = boom
        with self.assertRaises(SiteError):
            self.run_rewards()

    def test_done_reward_not_repeated_same_day(self):
        self.store.set_settings({'claim': True})
        self.run_rewards()
        self.site.calls.clear()
        self.assertEqual(self.run_rewards(), [])
        self.assertEqual(self.site.calls, [])


class BridgeSiteRewardTests(unittest.TestCase):
    def site(self):
        site = object.__new__(BridgeSite)
        site.account = lambda: '7'
        site.before_write = lambda: True
        site.work_day = DAY
        site.tool_windows = []
        site.deadline = 10 ** 12
        site.navigate = Mock()
        site.bridge = Mock()
        return site

    def test_reward_progress_unreadable_returns_none(self):
        site = self.site()
        error = BridgeError('x')
        error.code = 'DASHBOARD_UNREADABLE'
        site.bridge.command.side_effect = error
        self.assertIsNone(site.reward_progress())
        site.navigate.assert_called_with('/user/buzz-dashboard')

    def test_reward_progress_reloads_and_retries_when_unreadable(self):
        site = self.site()
        error = BridgeError('x')
        error.code = 'DASHBOARD_UNREADABLE'
        site.bridge.command.side_effect = [error, error, {'claim': [25, 25], 'thumbs': [40, 40], 'post': [0, 25]}]
        self.assertEqual(site.reward_progress()['claim'], (25, 25))
        self.assertEqual(site.navigate.call_count, 3)

    def test_reward_progress_gives_up_after_three_reads(self):
        site = self.site()
        error = BridgeError('x')
        error.code = 'DASHBOARD_UNREADABLE'
        site.bridge.command.side_effect = [error] * 5
        self.assertIsNone(site.reward_progress())
        self.assertEqual(site.bridge.command.call_count, 3)

    def test_reward_progress_returns_tuples(self):
        site = self.site()
        site.bridge.command.return_value = {'claim': [0, 25], 'thumbs': [4, 40], 'post': [25, 25]}
        self.assertEqual(site.reward_progress()['thumbs'], (4, 40))

    def test_create_post_reissues_publish_until_ready(self):
        site = self.site()
        replies = iter([{'started': True, 'noImage': False}, {'state': 'waiting'}, {'state': 'waiting'},
                        {'state': 'published'}])
        site.bridge.command.side_effect = lambda op, **kw: next(replies)
        result = site.create_post()
        self.assertEqual(result, {'noImage': False, 'state': 'published'})
        ops = [call.args[0] for call in site.bridge.command.call_args_list]
        self.assertEqual(ops, ['startPost', 'publishPost', 'publishPost', 'publishPost'])

    def test_create_post_no_image(self):
        site = self.site()
        site.bridge.command.return_value = {'started': False, 'noImage': True}
        self.assertEqual(site.create_post(), {'noImage': True, 'state': None})
        self.assertEqual(site.bridge.command.call_count, 1)

    def test_create_post_gives_up_after_deadline(self):
        site = self.site()
        site.POST_WAIT_SECONDS = 0
        replies = iter([{'started': True, 'noImage': False}] + [{'state': 'waiting'}] * 5)
        site.bridge.command.side_effect = lambda op, **kw: next(replies)
        self.assertEqual(site.create_post()['state'], 'timeout')

    def test_write_commands_respect_run_window(self):
        from civit_helper.core import RunWindowExpired
        site = self.site()
        site.before_write = lambda: False
        with self.assertRaises(RunWindowExpired):
            site.claim_buzz()
        site.bridge.command.assert_not_called()


if __name__ == '__main__':
    unittest.main()
