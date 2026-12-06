import tempfile
import unittest
from pathlib import Path

from civit_helper.state import Store, DEFAULT_SETTINGS

DAY = '2026-12-05'


class RewardsStateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = Store(Path(self.tmp.name) / 'state.db')
        self.addCleanup(self.store.close)

    def test_status_reports_which_rewards_are_done_today(self):
        day = self.store.status()['day']
        self.assertEqual(self.store.status()['rewards_done'], {'claim': False, 'thumbs': False, 'post': False})
        self.store.mark_reward(day, 'claim')
        self.assertEqual(self.store.status()['rewards_done'], {'claim': True, 'thumbs': False, 'post': False})

    def test_defaults_when_missing(self):
        self.assertEqual(self.store.settings(), DEFAULT_SETTINGS)
        self.assertEqual(DEFAULT_SETTINGS, {'heart': True, 'follow': True, 'claim': False, 'thumbs': False, 'post': False})

    def test_corrupt_settings_fall_back(self):
        with self.store.db:
            self.store.db.execute("INSERT INTO metadata VALUES ('settings', '{bad')")
        self.assertEqual(self.store.settings(), DEFAULT_SETTINGS)

    def test_partial_settings_fill_defaults(self):
        self.store.set_settings({'claim': True})
        result = self.store.settings()
        self.assertTrue(result['claim'])
        self.assertTrue(result['heart'])

    def test_unchecked_heart_zeroes_target(self):
        self.store.set_settings({'heart': False})
        self.assertEqual(self.store.day_targets(DAY), {'heart': 0, 'follow': 3})

    def test_add_round_ignores_mask_but_targets_still_masked(self):
        self.store.set_settings({'follow': False})
        targets = self.store.add_round(DAY)
        self.assertEqual(targets, {'heart': 100, 'follow': 6})
        self.assertEqual(self.store.day_targets(DAY), {'heart': 100, 'follow': 0})
        self.store.set_settings({'follow': True})
        self.assertEqual(self.store.day_targets(DAY), {'heart': 100, 'follow': 6})

    def test_rewards_pending_only_checked_and_undone(self):
        self.assertEqual(self.store.rewards_pending(DAY), [])
        self.store.set_settings({'claim': True, 'post': True})
        self.assertEqual(self.store.rewards_pending(DAY), ['claim', 'post'])
        self.store.mark_reward(DAY, 'claim')
        self.assertTrue(self.store.reward_done(DAY, 'claim'))
        self.assertEqual(self.store.rewards_pending(DAY), ['post'])
        self.assertEqual(self.store.rewards_pending('2026-12-06'), ['claim', 'post'])

    def test_warning_set_and_clear(self):
        self.assertEqual(self.store.warnings(), {})
        self.store.set_warning('post', '請去生成圖片')
        self.store.set_warning('thumbs', '可按 👍 的圖不足')
        self.assertEqual(self.store.warnings()['post'], '請去生成圖片')
        self.store.clear_warning('post')
        self.assertEqual(list(self.store.warnings()), ['thumbs'])
        self.store.clear_warning('missing')

    def test_attempt_counter_increments(self):
        self.assertEqual(self.store.reward_attempts(DAY, 'post'), 0)
        self.assertEqual(self.store.add_reward_attempt(DAY, 'post'), 1)
        self.assertEqual(self.store.add_reward_attempt(DAY, 'post'), 2)
        self.assertEqual(self.store.reward_attempts('2026-12-06', 'post'), 0)


if __name__ == '__main__':
    unittest.main()


class DoneTodayTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = Store(Path(self.tmp.name) / 'state.db')
        self.addCleanup(self.store.close)

    def finish_main(self):
        for kind, n in (('heart', 50), ('follow', 3)):
            for i in range(n):
                self.store.prepare(DAY, kind, f'{kind}{i}')
                self.store.confirm(DAY, kind, f'{kind}{i}')

    def test_main_complete_but_checked_reward_pending_is_not_done_today(self):
        from civit_helper.core import is_done_today
        self.finish_main()
        self.assertTrue(is_done_today(self.store, DAY))
        self.store.set_settings({'claim': True})
        self.assertFalse(is_done_today(self.store, DAY))
        self.store.mark_reward(DAY, 'claim')
        self.assertTrue(is_done_today(self.store, DAY))

    def test_unchecked_follow_is_done_without_follows(self):
        from civit_helper.core import is_done_today
        self.store.set_settings({'follow': False})
        for i in range(50):
            self.store.prepare(DAY, 'heart', str(i))
            self.store.confirm(DAY, 'heart', str(i))
        self.assertTrue(is_done_today(self.store, DAY))

    def test_pending_action_is_never_done(self):
        from civit_helper.core import is_done_today
        self.finish_main()
        self.store.prepare(DAY, 'heart', 'x')
        self.assertFalse(is_done_today(self.store, DAY))

    def test_no_item_selected_detected(self):
        from civit_helper.core import nothing_selected
        self.assertFalse(nothing_selected(self.store))
        self.store.set_settings({'heart': False, 'follow': False})
        self.assertTrue(nothing_selected(self.store))
        self.store.set_settings({'post': True})
        self.assertFalse(nothing_selected(self.store))
