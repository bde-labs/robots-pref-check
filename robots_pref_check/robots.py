from __future__ import annotations
import re

UNRESERVED = b'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~'
HEX = b'0123456789abcdefABCDEF'


def normalize(data):
    out = bytearray()
    i = 0
    while i < len(data):
        c = data[i]
        if c == 37 and i + 2 < len(data) and data[i + 1] in HEX and data[i + 2] in HEX:
            value = int(data[i + 1:i + 3], 16)
            out.extend(bytes([value]) if value in UNRESERVED else ('%%%02X' % value).encode())
            i += 3
        else:
            out.extend(('%%%02X' % c).encode() if c < 0x21 or c >= 0x7f else bytes([c]))
            i += 1
    return bytes(out)


def matches(pattern, path):
    anchored = pattern.endswith(b'$')
    if anchored:
        pattern = pattern[:-1]
    prev = [False] * (len(path) + 1)
    prev[0] = True
    for c in pattern:
        row = [False] * (len(path) + 1)
        if c == 42:
            row[0] = prev[0]
            for j in range(1, len(row)):
                row[j] = prev[j] or row[j - 1]
        else:
            for j in range(1, len(row)):
                row[j] = prev[j - 1] and path[j - 1] == c
        prev = row
    return prev[-1] if anchored else any(prev)


def parse(body):
    data = body.encode('utf-8')
    if data.startswith(b'\xef\xbb\xbf'):
        data = data[3:]
    groups = []
    current = None
    has_rules = False
    infos = []
    for number, raw in enumerate(re.split(b'\r\n|\n|\r', data), 1):
        line = raw.split(b'#', 1)[0].strip(b' \t')
        if not line:
            continue
        key, sep, value = line.partition(b':')
        key = key.strip(b' \t').lower()
        value = value.strip(b' \t')
        valid_key = key in (b'user-agent', b'allow', b'disallow', b'content-usage')
        reason = key.decode('ascii', 'replace') if sep and key else 'invalid'
        valid = bool(sep and valid_key)
        if valid and key == b'user-agent':
            valid = bool(re.fullmatch(rb'(?:\*|[A-Za-z_-]+)', value))
            if valid:
                if current is None or has_rules:
                    current = {'agents': [], 'rules': [], 'usage': []}
                    groups.append(current)
                    has_rules = False
                current['agents'].append(value.lower().decode('ascii'))
        elif valid:
            valid = current is not None
            if valid and key in (b'allow', b'disallow') and value and value[:1] not in (b'/', b'*'):
                valid = False
            if valid:
                has_rules = True
                if key == b'content-usage':
                    if value.startswith(b'/'):
                        parts = re.split(rb'[ \t]', value, maxsplit=1)
                        pattern = normalize(parts[0])
                        pref = parts[1].lstrip(b' \t') if len(parts) > 1 else b''
                    else:
                        pattern, pref = b'', value
                    current['usage'].append((pattern, pref))
                elif value:
                    current['rules'].append((key.decode(), normalize(value)))
        if not valid:
            infos.append('ignored non-standard line %d (%s)' % (number, reason))
    return groups, infos


def select(groups, token):
    name = token.lower()
    selected = [g for g in groups if name in g['agents']]
    if not selected:
        name = '*'
        selected = [g for g in groups if name in g['agents']]
    return (name if selected else 'none'), selected


def evaluate(groups, token, path):
    name, selected = select(groups, token)
    path = normalize(path.encode('utf-8'))
    rules = [(kind, pattern) for g in selected for kind, pattern in g['rules'] if matches(pattern, path)]
    rules.sort(key=lambda x: (-len(x[1]), 0 if x[0] == 'allow' else 1, x[1]))
    rule = rules[0] if rules and path != b'/robots.txt' else None
    crawl = rule is None or rule[0] == 'allow'
    matched = rule[0] + ':' + rule[1].decode('ascii') if rule else None
    usages = [(pattern, pref) for g in selected for pattern, pref in g['usage'] if not pattern or matches(pattern, path)]
    if usages:
        length = max(len(pattern) for pattern, _ in usages)
        usages = [pref for pattern, pref in usages if len(pattern) == length]
    return name, crawl, matched, usages
