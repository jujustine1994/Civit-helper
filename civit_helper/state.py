import json
import logging
import os
import sqlite3
from datetime import datetime, timedelta, timezone
from logging.handlers import TimedRotatingFileHandler
from pathlib import Path

from .i18n import msg

ROOT = Path(__file__).resolve().parent.parent
RUNTIME = ROOT / 'runtime'
TAIPEI = timezone(timedelta(hours=8), 'Asia/Taipei')
TARGETS = {'heart': 50, 'follow': 3}
REWARD_KEYS = ('claim', 'thumbs', 'post')
SETTING_KEYS = ('heart', 'follow') + REWARD_KEYS
DEFAULT_SETTINGS = {'heart': True, 'follow': True, 'claim': False, 'thumbs': False, 'post': False}


def taipei_now():
    return datetime.now(TAIPEI)


def setup_logging(source):
    folder = RUNTIME / 'logs'
    folder.mkdir(parents=True, exist_ok=True)
    handler = TimedRotatingFileHandler(folder / 'civit.log', when='midnight',
                                      backupCount=30, encoding='utf-8')
    formatter = logging.Formatter(f'%(asctime)s %(levelname)s [{source}] %(message)s')
    formatter.converter = lambda stamp: datetime.fromtimestamp(stamp, TAIPEI).timetuple()
    handler.setFormatter(formatter)
    logging.basicConfig(level=logging.INFO, handlers=[handler], force=True)


class BusyError(RuntimeError):
    pass


class RunLock:
    """OS byte lock; Windows releases it automatically on process termination."""
    def __init__(self, path):
        self.path = Path(path)
        self.file = None

    def __enter__(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.file = open(self.path, 'a+b')
        self.file.seek(0, os.SEEK_END)
        if self.file.tell() == 0:
            self.file.write(b'0')
            self.file.flush()
        self.file.seek(0)
        try:
            if os.name == 'nt':
                import msvcrt
                msvcrt.locking(self.file.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            self.file.close()
            self.file = None
            raise BusyError(msg('state.busy')) from exc
        return self

    def __exit__(self, *args):
        if self.file:
            self.file.close()


class Store:
    def __init__(self, path=None):
        path = Path(path or RUNTIME / 'state.db')
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, timeout=15)
        self.db.execute('PRAGMA journal_mode=WAL')
        self.db.executescript('''
            CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS actions (
                day TEXT NOT NULL, kind TEXT NOT NULL CHECK(kind IN ('heart','follow')),
                target TEXT NOT NULL, status TEXT NOT NULL,
                created TEXT NOT NULL, confirmed TEXT,
                PRIMARY KEY(kind, target));
            CREATE TABLE IF NOT EXISTS runs (
                id INTEGER PRIMARY KEY, started TEXT NOT NULL, ended TEXT,
                source TEXT NOT NULL, status TEXT NOT NULL, message TEXT NOT NULL);
        ''')
        self.db.commit()

    def close(self):
        self.db.close()

    def bind(self, account):
        account = str(account)
        row = self.db.execute("SELECT value FROM metadata WHERE key='account'").fetchone()
        if row and row[0] != account:
            raise ValueError(msg('state.account_mismatch'))
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO metadata VALUES ('account', ?)", (account,))

    def reset_day(self, day):
        """Zero today's heart/follow counters (manual run). Rows stay, so dedupe and history keep working."""
        marks = self._reset_marks(day) + [taipei_now().isoformat()]
        self._set_meta('resets:' + day, json.dumps(marks))
        with self.db:
            self.db.execute('DELETE FROM metadata WHERE key=?', ('targets:' + day,))

    def _reset_marks(self, day):
        try:
            marks = json.loads(self._meta('resets:' + day, '[]'))
            return marks if isinstance(marks, list) else []
        except ValueError:
            return []

    def _counted_since(self, day, upto=None):
        """Start of the current count: the latest reset not after `upto` (or the latest overall)."""
        marks = [m for m in self._reset_marks(day) if upto is None or m <= upto]
        return max(marks) if marks else ''

    def progress(self, day):
        result = dict.fromkeys(TARGETS, 0)
        for kind, count in self.db.execute(
                "SELECT kind,COUNT(*) FROM actions WHERE day=? AND status='confirmed' AND confirmed>=? GROUP BY kind",
                (day, self._counted_since(day))):
            result[kind] = count
        return result

    def day_targets(self, day):
        """Daily goal; raised by an extra manual round, otherwise the default 50/3."""
        enabled = self.settings()
        return {kind: (n if enabled[kind] else 0) for kind, n in self._raw_targets(day).items()}

    def _raw_targets(self, day):
        row = self.db.execute('SELECT value FROM metadata WHERE key=?', ('targets:' + day,)).fetchone()
        return json.loads(row[0]) if row else dict(TARGETS)

    def _meta(self, key, default=None):
        row = self.db.execute('SELECT value FROM metadata WHERE key=?', (key,)).fetchone()
        return row[0] if row else default

    def _set_meta(self, key, value):
        with self.db:
            self.db.execute('INSERT OR REPLACE INTO metadata VALUES (?,?)', (key, value))

    def settings(self):
        """Which daily items are enabled; missing or corrupt data falls back to the defaults."""
        result = dict(DEFAULT_SETTINGS)
        try:
            saved = json.loads(self._meta('settings', '{}'))
            if isinstance(saved, dict):
                result.update({k: bool(v) for k, v in saved.items() if k in SETTING_KEYS})
        except ValueError:
            pass
        return result

    def set_settings(self, values):
        merged = self.settings()
        merged.update({k: bool(v) for k, v in values.items() if k in SETTING_KEYS})
        self._set_meta('settings', json.dumps(merged))

    def language(self):
        from .i18n import is_supported
        value = self._meta('language', '')
        return value if is_supported(value) else ''

    def set_language(self, code):
        self._set_meta('language', code)

    def reward_done(self, day, name):
        return self._meta(f'reward:{day}:{name}') is not None

    def mark_reward(self, day, name, value='done'):
        self._set_meta(f'reward:{day}:{name}', value)

    def reward_attempts(self, day, name):
        return int(self._meta(f'attempt:{day}:{name}', '0'))

    def add_reward_attempt(self, day, name):
        count = self.reward_attempts(day, name) + 1
        self._set_meta(f'attempt:{day}:{name}', str(count))
        return count

    def rewards_pending(self, day):
        enabled = self.settings()
        return [name for name in REWARD_KEYS if enabled[name] and not self.reward_done(day, name)]

    def warnings(self):
        try:
            data = json.loads(self._meta('warnings', '{}'))
            return data if isinstance(data, dict) else {}
        except ValueError:
            return {}

    def set_warning(self, code, message):
        data = self.warnings()
        data[code] = message
        self._set_meta('warnings', json.dumps(data, ensure_ascii=False))

    def clear_warning(self, code):
        data = self.warnings()
        if data.pop(code, None) is not None:
            self._set_meta('warnings', json.dumps(data, ensure_ascii=False))

    def add_round(self, day):
        """One more full round on top of what is already confirmed today."""
        done = self.progress(day)
        targets = {kind: max(done[kind], self._raw_targets(day)[kind]) + n for kind, n in TARGETS.items()}
        with self.db:
            self.db.execute('INSERT OR REPLACE INTO metadata VALUES (?,?)', ('targets:' + day, json.dumps(targets)))
        return targets

    def seen(self, kind, target):
        return self.db.execute('SELECT 1 FROM actions WHERE kind=? AND target=?',
                               (kind, str(target))).fetchone() is not None

    def prepare(self, day, kind, target):
        if kind not in TARGETS:
            raise ValueError('unknown action kind')
        with self.db:
            self.db.execute('INSERT INTO actions VALUES (?,?,?,?,?,NULL)',
                            (day, kind, str(target), 'pending', taipei_now().isoformat()))

    def confirm(self, day, kind, target):
        with self.db:
            self.db.execute("UPDATE actions SET status='confirmed',confirmed=? WHERE day=? AND kind=? AND target=?",
                            (taipei_now().isoformat(), day, kind, str(target)))
        logging.info('confirmed day=%s kind=%s target=%s', day, kind, target)

    def pending(self):
        return self.db.execute("SELECT day,kind,target FROM actions WHERE status='pending' ORDER BY created").fetchall()

    def discard_pending(self, kind, target):
        with self.db:
            self.db.execute("DELETE FROM actions WHERE kind=? AND target=? AND status='pending'", (kind, target))

    def start_run(self, source):
        with self.db:
            # Only called while holding the process lock: no live predecessor exists.
            self.db.execute("UPDATE runs SET status='interrupted',ended=?,message=? WHERE ended IS NULL",
                            (taipei_now().isoformat(), msg('run.interrupted')))
            cursor = self.db.execute('INSERT INTO runs(started,source,status,message) VALUES (?,?,?,?)',
                                     (taipei_now().isoformat(), source, 'running', msg('run.running')))
        return cursor.lastrowid

    def end_run(self, run_id, status, message):
        with self.db:
            self.db.execute('UPDATE runs SET ended=?,status=?,message=? WHERE id=?',
                            (taipei_now().isoformat(), status, message, run_id))

    def history(self, limit=200):
        """Task runs only (not doctor/inspect/login), newest first, with actions confirmed during each run."""
        rows = self.db.execute(
            "SELECT id,started,ended,source,status,message FROM runs WHERE source LIKE '%/run' ORDER BY id DESC LIMIT ?",
            (limit,)).fetchall()
        result = []
        for run_id, started, ended, source, status, message in rows:
            counts = dict.fromkeys(TARGETS, 0)
            total = dict.fromkeys(TARGETS, 0)
            if ended:
                for kind, count in self.db.execute(
                        "SELECT kind,COUNT(*) FROM actions WHERE status='confirmed' AND confirmed>=? AND confirmed<=? GROUP BY kind",
                        (started, ended)):
                    counts[kind] = count
            # Day total as it stood when this run ended, not the day's final total.
            for kind, count in self.db.execute(
                    "SELECT kind,COUNT(*) FROM actions WHERE day=? AND status='confirmed' AND confirmed>=? AND confirmed<=? GROUP BY kind",
                    (started[:10], self._counted_since(started[:10], ended or started), ended or started)):
                total[kind] = count
            result.append({'id': run_id, 'started': started, 'ended': ended, 'source': source.split('/')[0],
                           'status': status, 'message': message, 'added': counts, 'day_total': total})
        return result

    def status(self):
        row = self.db.execute('SELECT started,ended,source,status,message FROM runs ORDER BY id DESC LIMIT 1').fetchone()
        return {'day': taipei_now().date().isoformat(),
                'progress': self.progress(taipei_now().date().isoformat()),
                'targets': self.day_targets(taipei_now().date().isoformat()),
                'pending': len(self.pending()),
                'settings': self.settings(), 'warnings': self.warnings(),
                'rewards_pending': self.rewards_pending(taipei_now().date().isoformat()),
                'rewards_done': {name: self.reward_done(taipei_now().date().isoformat(), name) for name in REWARD_KEYS},
                'last_run': dict(zip(('started', 'ended', 'source', 'status', 'message'), row)) if row else None}
