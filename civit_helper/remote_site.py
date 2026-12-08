import json
import logging
import threading
import time
from urllib.parse import quote

from .bridge import Bridge, BridgeError
from .core import RunWindowExpired
from .i18n import msg
from .logtext import LOG
from .daily_chrome import DailyChrome, chrome_windows, minimize_windows
from .site import ChromeSite, SiteError, LoginRequired, VerificationRequired, decode_trpc, follow_state
from .state import taipei_now


class BridgeSite(ChromeSite):
    """Same core interface, implemented by the extension in the user's Chrome."""
    tool_windows = ()

    def __enter__(self):
        self.bridge = Bridge()
        self.bridge.__enter__()
        self.tool_windows = []
        self.chrome = None
        try:
            # Start Chrome only after the bridge listens, so the extension's onStartup poll
            # connects at once instead of waiting ~30 s for the next alarm.
            self.chrome = DailyChrome()
            self.chrome.__enter__()
            # Chrome ignores the extension's minimized state on Windows (seen live 2026-10-20),
            # so the window that appears during init is minimized from here instead.
            before = set(chrome_windows())
            done = threading.Event()

            def watch():
                while not done.wait(0.2):
                    for hwnd in chrome_windows():
                        if hwnd not in before and hwnd not in self.tool_windows:
                            self.tool_windows.append(hwnd)
                    minimize_windows(self.tool_windows)

            watcher = threading.Thread(target=watch, daemon=True)
            watcher.start()
            try:
                data = self.bridge.command('init', timeout=110)
            finally:
                done.set()
                watcher.join(timeout=2)
            minimize_windows(self.tool_windows)
            self.client_headers = data['headers']
            self.feed_filters = data['filters']
            if 'browsingLevel' not in self.feed_filters:
                raise SiteError(msg('remote.feed_scope'))
            return self
        except BaseException:
            self.__exit__()
            raise

    def __exit__(self, *args):
        try:
            self.bridge.command('close', timeout=10)
        except BridgeError:
            import logging
            logging.warning(LOG['close_unconfirmed'])
        finally:
            try:
                if self.chrome:
                    self.chrome.__exit__(*args)
            finally:
                self.bridge.__exit__()

    def _get_json(self, path, params=None, headers=None):
        self._budget()
        try:
            result = self.bridge.command('read', path=path, params=params, headers=headers or {})
        except BridgeError as exc:
            self._translate(exc)
        status = result.get('status')
        if status == 401:
            raise LoginRequired(msg('remote.login_required'))
        if status in (403, 429):
            raise VerificationRequired(msg('remote.verification'))
        if status != 200 or 'json' not in result.get('contentType', ''):
            raise SiteError(msg('remote.read_failed'))
        return result['data']

    def query(self, method, data=None):
        headers = {**self.client_headers, 'x-client-date': str(int(time.time() * 1000))}
        params = {'input': json.dumps({'json': data}, separators=(',', ':'))} if data is not None else None
        return decode_trpc(self._get_json('/api/trpc/' + method, params, headers))

    def navigate(self, path):
        self._budget()
        try:
            self.bridge.command('navigate', path=path)
        except BridgeError as exc:
            self._translate(exc)
        finally:
            minimize_windows(self.tool_windows)

    @staticmethod
    def _translate(exc):
        code = getattr(exc, 'code', None)
        if code == 'WINDOW_EXPIRED':
            raise RunWindowExpired() from exc
        if code == 'LOGIN_REQUIRED':
            raise LoginRequired(str(exc)) from exc
        if code == 'VERIFICATION_REQUIRED':
            raise VerificationRequired(str(exc)) from exc
        raise SiteError(str(exc)) from exc

    def apply(self, kind, target):
        if self.state(kind, target) is not False:
            raise SiteError(msg('site.already_done'))
        account = self.account()
        username = self._creator_name(target) if kind == 'follow' else None
        for attempt in range(1, self.PAGE_ATTEMPTS + 1):
            if attempt > 1 and self.state(kind, target) is not False:
                raise SiteError(msg('site.already_done'))
            args = {'kind': kind, 'target': str(target), 'accountId': account,
                    'day': self.work_day,
                    'expiresAt': min(self.write_expires_at, int((time.time() + 110) * 1000)),
                    'headers': {**self.client_headers, 'x-client-date': str(int(time.time() * 1000))}}
            if username is not None:
                args['username'] = username
            if not self.before_write():
                raise RunWindowExpired()
            try:
                result = self.bridge.command('action', timeout=110, **args)
                break
            except BridgeError as exc:
                # BUTTON_MISSING is raised before any click, so reloading the page and retrying is safe.
                if getattr(exc, 'code', None) == 'BUTTON_MISSING' and attempt < self.PAGE_ATTEMPTS:
                    logging.warning(LOG['button_missing_retry'], attempt)
                    continue
                self._translate(exc)
            finally:
                minimize_windows(self.tool_windows)
        if not isinstance(result, dict) or result.get('accepted') is not True:
            raise SiteError(msg('remote.no_confirmation'))

    PAGE_ATTEMPTS = 3  # first load plus up to 2 reloads when the heart/follow control is missing
    POST_WAIT_SECONDS = 300  # images need ~2 minutes before Publish becomes clickable

    def _reward_command(self, op, *, write=False, timeout=110, **args):
        self._budget()
        if write and not self.before_write():
            raise RunWindowExpired()
        account = self.account()
        if write and not self.before_write():
            raise RunWindowExpired()
        try:
            return self.bridge.command(op, timeout=timeout, accountId=account, day=self.work_day, **args)
        except BridgeError as exc:
            self._translate(exc)
        finally:
            if op not in ('startPost', 'publishPost'):  # the Post steps need the window shown; create_post re-minimizes
                minimize_windows(self.tool_windows)

    def reward_progress(self):
        """Blue 'Ways to earn' progress as {claim|thumbs|post: (done, max)}, or None when it cannot be read."""
        for attempt in range(1, self.PAGE_ATTEMPTS + 1):
            self.navigate('/user/buzz-dashboard')
            try:
                data = self.bridge.command('rewardsProgress', timeout=60, accountId=self.account(), day=self.work_day)
                return {key: tuple(value) for key, value in data.items()}
            except BridgeError as exc:
                if getattr(exc, 'code', None) != 'DASHBOARD_UNREADABLE':
                    self._translate(exc)
                logging.warning(LOG['dashboard_unreadable'], attempt)  # read-only: reload and retry
            finally:
                minimize_windows(self.tool_windows)
        return None

    def claim_buzz(self):
        self.navigate('/generate')
        return self._reward_command('claimBuzz', write=True)

    def thumbs_up(self, limit):
        self.navigate('/generate')
        return self._reward_command('thumbsUp', write=True, limit=int(limit))

    def create_post(self):
        """Tick one generated image, press Post, then wait for Publish to become clickable and press it once."""
        try:
            self.navigate('/generate')
            started = self._reward_command('startPost', write=True)
            if not started.get('started'):
                return {'noImage': True, 'state': None}
            end = time.monotonic() + self.POST_WAIT_SECONDS
            while True:
                reply = self._reward_command('publishPost', write=True, waitMs=50000, timeout=90)
                if reply['state'] != 'waiting':
                    return {'noImage': False, 'state': reply['state']}
                logging.info(LOG['publish_waiting'], reply.get('diag'))
                if time.monotonic() >= end:
                    return {'noImage': False, 'state': 'timeout'}
        finally:
            minimize_windows(self.tool_windows)

    def inspect(self):
        result = {'browser_mode': 'daily_chrome_extension', 'frontend_observed': bool(self.client_headers),
                  'write_actions_tested': False}
        try:
            result['account'] = self.account()
            result['logged_in'] = True
            follow_state(self.query('user.getFollowingUsers'), result['account'])
            result['following_readable'] = True
        except LoginRequired as exc:
            result.update(logged_in=False, message=str(exc))
        data = self.query('image.getInfinite', {**self.feed_filters, 'limit': 3, 'sort': 'Newest',
                                               'period': 'AllTime', 'types': ['image']})
        batch = self._batch(data.get('items', []))
        if not batch:
            raise SiteError(msg('remote.no_feed'))
        result['candidate_count'] = len(batch)
        self.navigate('/images/' + batch[0]['image'])
        result.update(self.bridge.command('probeHeart'))
        if result.get('logged_in'):
            result['heart_state_readable'] = type(self.state('heart', batch[0]['image'])) is bool
        self.navigate('/user/' + quote(self._creator_name(batch[0]['author']), safe=''))
        result.update(self.bridge.command('probeFollow'))
        return result
