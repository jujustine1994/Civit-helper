import time
import unittest
from unittest.mock import MagicMock, Mock, patch
from civit_helper.bridge import BridgeError
from civit_helper.core import RunWindowExpired
from civit_helper.remote_site import BridgeSite
from civit_helper.site import SiteError


class RemoteSiteTests(unittest.TestCase):
    def site(self):
        site = object.__new__(BridgeSite)
        site.state = lambda *args: False
        site.account = lambda: '7'
        site.before_write = lambda: True
        site.client_headers = {'x-client': 'web'}
        site.work_day = '2020-01-01'
        site.write_expires_at = int((time.time() + 2) * 1000)
        site.bridge = Mock()
        site.bridge.command.return_value = {'accepted': True}
        return site

    def test_remote_action_keeps_original_day_and_deadline(self):
        site = self.site()
        site.apply('heart', '42')
        args = site.bridge.command.call_args.kwargs
        self.assertEqual(args['day'], '2020-01-01')
        self.assertLessEqual(args['expiresAt'], site.write_expires_at)

    def test_remote_checks_window_after_account_read(self):
        site = self.site()
        allowed = [True]
        site.before_write = lambda: allowed[0]
        def account():
            allowed[0] = False
            return '7'
        site.account = account
        with self.assertRaises(RunWindowExpired):
            site.apply('heart', '42')
        site.bridge.command.assert_not_called()

    @staticmethod
    def missing():
        error = BridgeError('找不到可靠的操作入口')
        error.code = 'BUTTON_MISSING'
        return error

    def test_missing_button_reloads_page_and_succeeds(self):
        site = self.site()
        site.bridge.command.side_effect = [self.missing(), self.missing(), {'accepted': True}]
        site.apply('heart', '42')
        self.assertEqual(site.bridge.command.call_count, 3)

    def test_missing_button_gives_up_after_three_attempts(self):
        site = self.site()
        site.bridge.command.side_effect = [self.missing()] * 5
        with self.assertRaises(SiteError):
            site.apply('heart', '42')
        self.assertEqual(site.bridge.command.call_count, 3)

    def test_other_errors_are_not_retried(self):
        site = self.site()
        error = BridgeError('不唯一')
        error.code = 'AMBIGUOUS'
        site.bridge.command.side_effect = [error, {'accepted': True}]
        with self.assertRaises(SiteError):
            site.apply('heart', '42')
        self.assertEqual(site.bridge.command.call_count, 1)

    def test_retry_refuses_when_target_already_done(self):
        site = self.site()
        states = iter([False, True])
        site.state = lambda *args: next(states)
        site.bridge.command.side_effect = [self.missing(), {'accepted': True}]
        with self.assertRaises(SiteError):
            site.apply('heart', '42')
        self.assertEqual(site.bridge.command.call_count, 1)

    def test_retry_stops_when_run_window_closed(self):
        site = self.site()
        allowed = iter([True, False])
        site.before_write = lambda: next(allowed)
        site.bridge.command.side_effect = [self.missing(), {'accepted': True}]
        with self.assertRaises(RunWindowExpired):
            site.apply('heart', '42')
        self.assertEqual(site.bridge.command.call_count, 1)

    def test_only_window_created_during_init_is_minimized(self):
        windows = [[1], [1, 2]]  # 1 = user's existing window, 2 = tool window from init
        bridge = MagicMock()
        bridge.command.side_effect = lambda op, **kw: (time.sleep(0.5), {'headers': {}, 'filters': {'browsingLevel': 1}})[1]
        order = []
        bridge.__enter__.side_effect = lambda: order.append('bridge')
        chrome = MagicMock()
        chrome.__enter__.side_effect = lambda: order.append('chrome')
        with patch('civit_helper.remote_site.Bridge', return_value=bridge), \
                patch('civit_helper.remote_site.DailyChrome', return_value=chrome), \
                patch('civit_helper.remote_site.chrome_windows', side_effect=lambda: windows[0] if len(windows) == 1 else windows.pop(0)), \
                patch('civit_helper.remote_site.minimize_windows') as minimize:
            site = BridgeSite().__enter__()
            site.__exit__(None, None, None)
        # Chrome must start after the bridge listens, or the extension waits ~30 s for an alarm.
        self.assertEqual(order, ['bridge', 'chrome'])
        chrome.__exit__.assert_called_once()
        self.assertEqual(site.tool_windows, [2])
        self.assertTrue(all(1 not in call.args[0] for call in minimize.call_args_list))
        minimize.assert_called_with([2])


if __name__ == '__main__':
    unittest.main()
