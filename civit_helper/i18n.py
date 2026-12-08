"""Display-text lookup for the desktop UI.

UI text goes through t(). Messages that are stored (runs.message, warnings, exception text)
are saved as language-neutral tokens by msg() and turned into text only when shown by render(),
so a run recorded under one language still reads correctly after the language is changed.
civit.log is technical and always rendered in the base language.
"""
import importlib
import json
import re

LANGUAGES = [('zh_tw', '繁體中文'), ('zh_cn', '简体中文'), ('en', 'English'), ('ja', '日本語')]
DEFAULT_LANG = 'zh_tw'
FALLBACK_LANG = 'zh_tw'

_codes = [code for code, _ in LANGUAGES]
_current = DEFAULT_LANG
_cache = {}
_OPEN, _CLOSE = '⟦', '⟧'
_TOKEN = re.compile(_OPEN + r'([a-zA-Z0-9_.]+)(?:\|([^' + _CLOSE + r']*))?' + _CLOSE)


def is_supported(lang):
    return lang in _codes


def set_lang(lang):
    global _current
    _current = lang if is_supported(lang) else DEFAULT_LANG
    return _current


def get_lang():
    return _current


def strings(lang):
    if lang not in _cache:
        try:
            _cache[lang] = importlib.import_module(f'civit_helper.locales.{lang}').STRINGS
        except (ImportError, AttributeError):
            _cache[lang] = {}
    return _cache[lang]


def t(key, /, **fmt):
    """Target language, then base language, then the key itself; never raises."""
    text = strings(_current).get(key)
    if text is None:
        text = strings(FALLBACK_LANG).get(key)
    if text is None:
        return key
    if not fmt:
        return text
    try:
        return text.format(**fmt)
    except (KeyError, IndexError, ValueError):
        return text


def msg(key, /, **params):
    """Language-neutral token for a message that gets stored; shown later by render()."""
    if not params:
        return f'{_OPEN}{key}{_CLOSE}'
    return f'{_OPEN}{key}|{json.dumps(params, ensure_ascii=True)}{_CLOSE}'


def render(text, lang=None):
    """Replace every token in `text`; plain (older, already-Chinese) text passes through."""
    if not isinstance(text, str) or _OPEN not in text:
        return text
    global _current
    previous = _current
    if lang is not None:
        _current = lang if is_supported(lang) else DEFAULT_LANG
    try:
        return _TOKEN.sub(_expand, text)
    finally:
        _current = previous


def _expand(match):
    key, raw = match.group(1), match.group(2)
    params = {}
    if raw:
        try:
            loaded = json.loads(raw)
            params = {k: render(v) if isinstance(v, str) else v for k, v in loaded.items()}
        except ValueError:
            params = {}
    return t(key, **params)
