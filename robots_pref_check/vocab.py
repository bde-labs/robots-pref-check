from __future__ import annotations
from .sf_dict import parse_dictionary


def categories(version):
    return ('train-ai', 'search') if version == '07' else ('train-ai', 'ai-use', 'search')


def parse_usage_prefs(data, version):
    values, failed = parse_dictionary(data)
    result = {}
    for key in categories(version):
        kind, value = values.get(key, (None, None))
        result[key] = value if kind == 'token' and value in ('y', 'n') else 'unknown'
    return result, failed


def combine(sources, version):
    result = {}
    for key in categories(version):
        values = [source[key] for source in sources]
        result[key] = 'n' if 'n' in values else 'y' if 'y' in values else 'unknown'
    return result
