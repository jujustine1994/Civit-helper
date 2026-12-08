import ast
import re
import tempfile
import unittest
from pathlib import Path

from civit_helper import i18n
from civit_helper.history import last_run_line, row_fields
from civit_helper.state import Store

ROOT = Path(__file__).resolve().parent.parent
CJK = re.compile(r'[\u4e00-\u9fff\u3040-\u30ff]')
PLACEHOLDER = re.compile(r'\{[a-zA-Z_][a-zA-Z0-9_]*\}')
LANGS = [code for code, _ in i18n.LANGUAGES]
# Files allowed to hold CJK literals: translation tables, language names, and the technical log text.
ALLOWED_FILES = {'i18n.py', 'logtext.py'}
# Data, not UI text: the old reward separator stored in runs recorded before tokens existed.
ALLOWED_LITERALS = {'｜獎勵：'}


def hardcoded_cjk(path):
    tree = ast.parse(path.read_text(encoding='utf-8'))
    docs = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.ClassDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
                docs.add(id(first.value))
    return [(n.lineno, n.value) for n in ast.walk(tree)
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and CJK.search(n.value)
            and id(n) not in docs and n.value not in ALLOWED_LITERALS]


class TableTests(unittest.TestCase):
    def test_every_language_has_the_same_keys(self):
        base = set(i18n.strings('zh_tw'))
        self.assertGreater(len(base), 150)
        for lang in LANGS:
            keys = set(i18n.strings(lang))
            self.assertEqual(base - keys, set(), lang)
            self.assertEqual(keys - base, set(), lang)

    def test_placeholders_match(self):
        base = i18n.strings('zh_tw')
        for lang in LANGS:
            for key, text in i18n.strings(lang).items():
                self.assertEqual(set(PLACEHOLDER.findall(text)), set(PLACEHOLDER.findall(base[key])), f'{lang}/{key}')

    def test_other_languages_are_really_translated(self):
        base = i18n.strings('zh_tw')
        for lang in ('en', 'ja'):
            same = [k for k, v in i18n.strings(lang).items() if v == base[k]]
            self.assertLess(len(same), 20, (lang, same))


class SourceTests(unittest.TestCase):
    def test_no_hardcoded_cjk_in_code(self):
        files = [ROOT / 'app.py'] + sorted((ROOT / 'civit_helper').glob('*.py'))
        scanned = [p for p in files if p.name not in ALLOWED_FILES]
        self.assertIn('gui.py', {p.name for p in scanned})  # guards against scanning nothing
        for path in scanned:
            self.assertEqual(hardcoded_cjk(path), [], path.name)

    def test_nothing_shadows_the_translation_function(self):
        for path in [ROOT / 'app.py'] + sorted((ROOT / 'civit_helper').glob('*.py')):
            tree = ast.parse(path.read_text(encoding='utf-8'))
            for node in ast.walk(tree):
                if isinstance(node, ast.Name) and node.id == 't' and isinstance(node.ctx, ast.Store):
                    self.fail(f'{path.name}:{node.lineno} assigns to t')
                if isinstance(node, ast.arg) and node.arg == 't':
                    self.fail(f'{path.name}:{node.lineno} has a parameter named t')


class LookupTests(unittest.TestCase):
    def tearDown(self):
        i18n.set_lang('zh_tw')

    def test_msg_round_trips_in_every_language_and_nests(self):
        text = i18n.msg('rewards.failed_site', name=i18n.msg('rewards.label.claim'),
                        reason=i18n.msg('site.page_load', status=503))
        self.assertEqual(i18n.render(text, 'zh_tw'), 'Claim Buzz失敗：網站頁面無法載入（HTTP 503），稍後再試。')
        self.assertEqual(i18n.render(text, 'en'), 'Claim Buzz failed: The site page could not load (HTTP 503). Try again later.')
        self.assertIn('503', i18n.render(text, 'ja'))
        self.assertNotIn('\u27e6', i18n.render(text, 'zh_cn'))

    def test_plain_text_and_unknown_keys_pass_through(self):
        self.assertEqual(i18n.render('已完成'), '已完成')  # older rows were stored as plain Chinese
        self.assertEqual(i18n.t('no.such.key'), 'no.such.key')
        self.assertEqual(i18n.render(i18n.msg('no.such.key')), 'no.such.key')

    def test_render_with_language_does_not_change_the_current_one(self):
        i18n.set_lang('ja')
        i18n.render(i18n.msg('core.stalled'), 'en')
        self.assertEqual(i18n.get_lang(), 'ja')

    def test_bad_language_falls_back(self):
        self.assertEqual(i18n.set_lang('xx'), 'zh_tw')
        self.assertEqual(i18n.set_lang(None), 'zh_tw')


class HistoryLanguageTests(unittest.TestCase):
    def tearDown(self):
        i18n.set_lang('zh_tw')

    def test_last_run_and_rows_follow_the_language(self):
        run = {'started': '2026-12-07T04:00:01+08:00', 'ended': '2026-12-07T04:03:20+08:00',
               'source': 'scheduled/run', 'status': 'complete'}
        i18n.set_lang('en')
        self.assertEqual(last_run_line(run), 'Last run: 12-07 04:00 · Scheduled · ✅ Done · took 3m 19s')
        i18n.set_lang('zh_tw')
        self.assertIn('排程', last_run_line(run))

    def test_stored_message_is_shown_in_the_current_language(self):
        run = {'started': '2026-12-07T04:00:00+08:00', 'ended': '2026-12-07T04:01:00+08:00', 'source': 'manual',
               'status': 'error', 'message': i18n.msg('core.stalled'), 'added': {'heart': 0, 'follow': 0},
               'day_total': {'heart': 0, 'follow': 0}}
        i18n.set_lang('en')
        self.assertIn('stalled', row_fields(run)['note'])
        i18n.set_lang('ja')
        self.assertIn('停滞', row_fields(run)['note'])


class LanguageSettingTests(unittest.TestCase):
    def test_language_is_saved_and_bad_values_ignored(self):
        with tempfile.TemporaryDirectory() as folder:
            store = Store(Path(folder) / 'state.db')
            try:
                self.assertEqual(store.language(), '')
                store.set_language('ja')
                self.assertEqual(store.language(), 'ja')
                store.set_language('xx')
                self.assertEqual(store.language(), '')
            finally:
                store.close()


if __name__ == '__main__':
    unittest.main()
