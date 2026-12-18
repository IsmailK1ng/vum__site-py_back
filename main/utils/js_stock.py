"""Разбор JS-файла остатков (выгрузка склада) для импорта в админку.

Ждёт вид:
    export const meta = {"date": "2026-12-16", "warehouse": "..."};
    export const items = [ {"code": "1101010-XQ11-01", "qty": 2, ...}, ... ];

Файл не выполняется: берётся только JSON-часть.
"""
import json
import re

# Кириллические буквы, неотличимые на вид от латинских: в выгрузках склада они встречаются в артикулах
_LOOKALIKE = str.maketrans('АВЕКМНОРСТХ×', 'ABEKMHOPCTXX')


def code_key(code):
    """Ключ для сравнения артикулов, записанных с мелкими различиями (пробелы, регистр, раскладка)."""
    return re.sub(r'\s+', '', code).upper().translate(_LOOKALIKE)


def split_code_variants(code, name):
    """Как мог выглядеть артикул, если выгрузка склада разрезала его между кодом и названием."""
    variants = []
    words = name.split()
    if words and not re.search('[а-яё]', words[0], re.I):
        variants.append(f'{code} {words[0]}')       # «GB/T» + «91-5X40 Открытый палец»
    glued = re.match(r'([A-Z])(?=[А-ЯЁ][а-яё])', name)
    if glued:
        variants.append(f'{code}-{glued[1]}')       # «3501407-DR560» + «BФрикционная…»
    tail = re.search(r'-[А-ЯЁ][а-яё]+$', code)
    if tail:
        variants.append(code[:tail.start()])        # «198906K-Узел»
    return variants


def same_name(file_name, part_name):
    """В файле после русского названия идёт английское — сравниваем начало."""
    part_name = ' '.join(part_name.split()).lower()
    return bool(part_name) and ' '.join(file_name.split()).lower().startswith(part_name)


def _json_after(text, name, opening, closing):
    found = re.search(r'\b%s\s*=\s*\%s' % (name, opening), text)
    if not found:
        return None
    start = found.end() - 1
    end = text.find(closing + ';', start)
    if end < 0:
        end = text.rfind(closing)
    chunk = re.sub(r',(\s*\%s)$' % closing, r'\1', text[start:end + 1])
    return json.loads(chunk)


def parse_js_stock(text):
    """Возвращает (meta, rows, bad). rows — [(код, количество, название)], bad — строки, которые не разобрать.
    ValueError, если в файле нет списка items."""
    items = _json_after(text, 'items', '[', ']')
    if not isinstance(items, list):
        raise ValueError('no items')
    try:
        meta = _json_after(text, 'meta', '{', '}') or {}
    except ValueError:
        meta = {}

    rows, bad = [], []
    for item in items:
        code = str(item.get('code') or '').strip() if isinstance(item, dict) else ''
        qty = item.get('qty') if isinstance(item, dict) else None
        if isinstance(qty, float) and qty.is_integer():
            qty = int(qty)
        if code and type(qty) is int and 0 <= qty < 2 ** 31:
            rows.append((code, qty, str(item.get('name') or '').strip()))
        else:
            bad.append(f'{code or "без кода"} — количество: {qty!r}')
    return meta, rows, bad
