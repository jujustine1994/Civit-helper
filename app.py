"""Shared entry point for the desktop tool and scheduled background runs."""
import argparse
import json
import logging
import sys
import time

from civit_helper.state import (RUNTIME, RunLock, Store, BusyError, TARGETS,
                                setup_logging, taipei_now)
from civit_helper.i18n import msg, render, set_lang
from civit_helper.core import execute, automatic_allowed, is_done_today, nothing_selected


def output(value):
    if sys.stdout:
        if isinstance(value, dict) and 'message' in value:
            value = {**value, 'message': render(value['message'])}
        print(json.dumps(value, ensure_ascii=True), flush=True)


def run_daily_rewards(store, site, day):
    """Optional rewards after the main task. Never changes the main result; returns text to append."""
    if not store.rewards_pending(day):
        return ''
    from civit_helper.history import REWARD_MARK
    from civit_helper.rewards import run_rewards
    try:
        lines = run_rewards(store, site, day)
    except Exception as exc:  # noqa: BLE001 - the main task already finished and is saved
        logging.warning('daily rewards stopped: %s', type(exc).__name__)
        safe = str(exc) if type(exc).__module__ in ('civit_helper.site', 'civit_helper.core') else type(exc).__name__
        lines = [msg('run.rewards_stopped', reason=safe)]
    return REWARD_MARK + msg('run.sep').join(lines) if lines else ''


def main(argv=None):
    parser = argparse.ArgumentParser(description='Civit Helper')
    parser.add_argument('command', nargs='?', default='gui',
                        choices=['gui', 'run', 'login', 'inspect', 'doctor', 'status', 'schedule-xml'])
    parser.add_argument('--source', choices=['manual', 'scheduled'], default='manual')
    args = parser.parse_args(argv)
    if args.command == 'gui':
        from civit_helper.gui import launch
        launch()
        return 0
    if args.command == 'schedule-xml':
        from pathlib import Path
        from civit_helper.schedule import task_xml
        from civit_helper.state import ROOT
        RUNTIME.mkdir(exist_ok=True)
        (RUNTIME / 'schedule.xml').write_text(
            task_xml(ROOT, Path(sys.executable).with_name('pythonw.exe')), encoding='utf-16')
        return 0
    if args.command == 'status':
        store = Store()
        try:
            output(store.status())
        finally:
            store.close()
        return 0
    if args.command == 'run' and args.source == 'scheduled' and not automatic_allowed(taipei_now()):
        output({'status': 'waiting', 'message': msg('run.not_window')})
        return 0
    store = None
    run_id = None
    try:
        with RunLock(RUNTIME / 'run.lock'):
            setup_logging(args.source + '/' + args.command)
            store = Store()
            set_lang(store.language())
            day = taipei_now().date().isoformat()
            if args.command == 'run' and nothing_selected(store):
                message = msg('run.nothing_selected')
                run_id = store.start_run(args.source + '/' + args.command)
                store.end_run(run_id, 'complete', message)
                output({'status': 'complete', 'message': message, 'progress': store.progress(day)})
                return 0
            if args.command == 'run' and args.source == 'manual':
                # A manual run is a redo (e.g. after a technical failure): count heart/follow from zero.
                store.reset_day(day)
                logging.info('manual run: heart/follow counters reset for %s', day)
            done_today = args.command == 'run' and is_done_today(store, day)
            if done_today:
                # Record it: otherwise the window keeps showing the previous diagnostic and
                # pressing 「立即執行」 looks like it did nothing.
                counts, targets = store.progress(day), store.day_targets(day)
                message = msg('run.done_today', heart=counts["heart"], heart_goal=targets["heart"], follow=counts["follow"], follow_goal=targets["follow"])
                run_id = store.start_run(args.source + '/' + args.command)
                store.end_run(run_id, 'complete', message)
                logging.info('run_id=%s already complete today; nothing to do', run_id)
                output({'status': 'complete', 'message': message, 'progress': counts})
                return 0
            run_id = store.start_run(args.source + '/' + args.command)
            logging.info('run_id=%s started', run_id)
            from civit_helper.notice import requires_warning, confirm_scheduled_run
            if requires_warning(args.command, args.source):
                message = msg('run.countdown')
                with store.db:
                    store.db.execute('UPDATE runs SET message=? WHERE id=?', (message, run_id))
                logging.info('run_id=%s %s', run_id, render(message, 'zh_tw'))
                try:
                    accepted = confirm_scheduled_run()
                except Exception:
                    store.end_run(run_id, 'error', msg('run.countdown_unavailable'))
                    logging.error('run_id=%s countdown UI unavailable; no browser work started', run_id)
                    return 2
                if not accepted:
                    message = msg('run.cancelled')
                    store.end_run(run_id, 'cancelled', message)
                    logging.info('run_id=%s %s', run_id, render(message, 'zh_tw'))
                    output({'status': 'cancelled', 'message': message})
                    return 0
                if taipei_now().date().isoformat() != day or not automatic_allowed(taipei_now()):
                    message = msg('run.left_window')
                    store.end_run(run_id, 'waiting', message)
                    output({'status': 'waiting', 'message': message})
                    return 0
            from civit_helper.site import LoginRequired, VerificationRequired
            from civit_helper.bridge import BridgeError, ensure_extension_config
            from civit_helper.remote_site import BridgeSite
            try:
                ensure_extension_config()
                if args.command == 'doctor':
                    from civit_helper.diagnostics import check_connection
                    with store.db:
                        store.db.execute('UPDATE runs SET message=? WHERE id=?', (msg('run.doctor_wait'), run_id))
                    result = check_connection()
                elif args.command == 'login':
                    from civit_helper.login import open_daily_browser
                    open_daily_browser()
                    result = {'status': 'setup_required', 'message': msg('run.login_opened')}
                else:
                    with store.db:
                        store.db.execute('UPDATE runs SET message=? WHERE id=?', (msg('run.bridge_wait'), run_id))
                    with BridgeSite(seconds=1200) as site:
                        if args.command == 'inspect':
                            diagnostic = site.inspect()
                            if diagnostic.get('logged_in'):
                                store.bind(diagnostic['account'])
                            (RUNTIME / 'diagnostic.json').write_text(json.dumps(diagnostic, ensure_ascii=False, indent=2), encoding='utf-8')
                            result = {'status': 'ready' if diagnostic.get('logged_in') else 'login_required',
                                      'message': (msg('run.inspect_ok') if diagnostic.get('logged_in') else
                                                  msg('run.inspect_login')),
                                      'diagnostic': diagnostic}
                        else:
                            result = execute(store, site)
                            if result['status'] in ('complete', 'partial', 'stalled'):
                                result['message'] += run_daily_rewards(store, site, day)
            except Exception as exc:
                from civit_helper.site import VerificationRequired
                if isinstance(exc, LoginRequired):
                    status = 'login_required'
                elif isinstance(exc, VerificationRequired):
                    status = 'verification_required'
                else:
                    status = 'error'
                # Do not dump arbitrary browser exceptions: they may contain auth URLs.
                safe = str(exc) if isinstance(exc, (LoginRequired, VerificationRequired, ValueError, BridgeError)) else (
                    str(exc) if type(exc).__module__ == 'civit_helper.site' else
                    msg('run.failed', name=type(exc).__name__))
                result = {'status': status, 'message': safe, 'progress': store.progress(day)}
            store.end_run(run_id, result['status'], result['message'])
            logging.info('run_id=%s result=%s', run_id, json.dumps({**result, 'message': render(result['message'], 'zh_tw')}, ensure_ascii=False))
            output(result)
            return 0 if result['status'] in ('complete', 'ready', 'setup_required') else 2
    except BusyError as exc:
        output({'status': 'busy', 'message': str(exc)})
        return 5
    finally:
        if store:
            store.close()


if __name__ == '__main__':
    raise SystemExit(main())
