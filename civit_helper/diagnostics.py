import json
from .bridge import Bridge, BridgeError
from .i18n import msg, render
from .daily_chrome import DailyChrome
from .state import RUNTIME, taipei_now


def check_connection(timeout=180):
    """Only health/ping traffic; never creates tabs or touches website data."""
    report = {'checked_at': taipei_now().isoformat(), 'website_actions': False}
    with Bridge() as bridge, DailyChrome():  # Chrome after the bridge listens (see BridgeSite).
        try:
            pong = bridge.command('ping', timeout=timeout)
            if not isinstance(pong, dict) or not isinstance(pong.get('version'), str):
                raise BridgeError(msg('diag.bad_response'))
            report.update(status='ready', message=msg('diag.ok'), extension=pong)
        except BridgeError as exc:
            message = msg('diag.old_extension') if getattr(exc, 'code', '') == 'INVALID_COMMAND' else str(exc)
            report.update(status='error', message=message)
        report['transport'] = bridge.diagnostics()
    RUNTIME.mkdir(exist_ok=True)
    (RUNTIME / 'connection-diagnostic.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    return report
