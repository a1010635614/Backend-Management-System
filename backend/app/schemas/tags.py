"""Canonical tag identity, without locale or transliteration dependencies."""
import unicodedata


def normalize_tags(value):
    if not isinstance(value, list) or len(value) > 64:
        raise ValueError('标签必须是列表，最多8个不同标签')
    result = set()
    for name in value:
        if not isinstance(name, str) or len(name) > 256:
            raise ValueError('每个标签须为1～24个字符')
        name = unicodedata.normalize('NFKC', name)
        if any(unicodedata.category(char).startswith('C') for char in name):
            raise ValueError('标签不能包含控制字符')
        name = ' '.join(name.split()).casefold()
        if not 1 <= len(name) <= 24:
            raise ValueError('每个标签须为1～24个字符')
        result.add(name)
    if len(result) > 8:
        raise ValueError('最多8个不同标签')
    return sorted(result)
