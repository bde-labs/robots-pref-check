from __future__ import annotations
import re
from . import robots, vocab


class InvalidCase(ValueError):
    pass


def shape(obj, required, optional=()):
    if not isinstance(obj, dict) or not set(required) <= set(obj) or set(obj) - set(required) - set(optional):
        raise InvalidCase('invalid object keys')


def validate(case):
    shape(case, ('robots', 'queries', 'stated'), ('content_usage_header',))
    rob = case['robots']
    if rob is not None:
        shape(rob, ('status', 'body'))
        status, body = rob['status'], rob['body']
        if not isinstance(status, int) or isinstance(status, bool) or not (200 <= status <= 299 or 400 <= status <= 599) or not isinstance(body, str):
            raise InvalidCase('invalid robots status or body')
        try:
            if len(body.encode('utf-8')) > 512000:
                raise InvalidCase('robots body too large')
        except UnicodeEncodeError:
            raise InvalidCase('invalid Unicode')
    header = case.get('content_usage_header')
    if header is not None and not isinstance(header, str):
        raise InvalidCase('invalid header')
    if not isinstance(case['queries'], list) or not case['queries'] or not isinstance(case['stated'], list):
        raise InvalidCase('invalid queries or stated')
    pairs = set()
    for query in case['queries']:
        shape(query, ('token', 'path'))
        token, path = query['token'], query['path']
        if not isinstance(token, str) or not re.fullmatch(r'[A-Za-z_-]+', token) or not isinstance(path, str) or not path.startswith('/') or any(ord(c) < 32 or ord(c) == 127 for c in path):
            raise InvalidCase('invalid query')
        try:
            path.encode('utf-8')
        except UnicodeEncodeError:
            raise InvalidCase('invalid Unicode')
        if (token, path) in pairs:
            raise InvalidCase('duplicate query')
        pairs.add((token, path))
    stated = set()
    for item in case['stated']:
        shape(item, ('token', 'path', 'group', 'crawl', 'matched_rule', 'prefs'))
        if not isinstance(item['token'], str) or not isinstance(item['path'], str) or not isinstance(item['group'], str) or not isinstance(item['crawl'], bool) or item['matched_rule'] is not None and not isinstance(item['matched_rule'], str):
            raise InvalidCase('invalid stated values')
        pref = item['prefs']
        if pref is not None and (not isinstance(pref, dict) or any(not isinstance(k, str) or not isinstance(v, str) for k, v in pref.items())):
            raise InvalidCase('invalid prefs')
        pair = (item['token'], item['path'])
        if pair in stated:
            raise InvalidCase('duplicate stated')
        stated.add(pair)
    if pairs != stated:
        raise InvalidCase('queries and stated differ')
    if header is not None:
        try:
            header.encode('utf-8')
        except UnicodeEncodeError:
            raise InvalidCase('invalid Unicode')


def display_prefs(prefs):
    if prefs is None:
        return 'N/A'
    return '{' + ', '.join('%s=%s' % (k, v) for k, v in prefs.items()) + '}'


def check(case, version):
    rob = case['robots']
    groups, infos = robots.parse(rob['body']) if rob is not None and 200 <= rob['status'] <= 299 else ([], [])
    findings = [{'check_id': 'robots-parse', 'severity': 'info', 'message': message} for message in infos]
    statements = {(s['token'], s['path']): s for s in case['stated']}
    results = []
    for query in case['queries']:
        token, path = query['token'], query['path']
        stated = statements[(token, path)]
        if rob is None or rob['status'] >= 400:
            group, crawl, rule, usages = 'none', rob is None or rob['status'] < 500, None, []
        else:
            group, crawl, rule, usages = robots.evaluate(groups, token, path)
        header = case.get('content_usage_header')
        sources = []
        failures = []
        for usage in usages:
            pref, failed = vocab.parse_usage_prefs(usage, version)
            sources.append(pref)
            failures.append(failed)
        if header is not None:
            pref, _ = vocab.parse_usage_prefs(header.encode('utf-8'), version)
            sources.append(pref)
        prefs = vocab.combine(sources, version) if crawl else None
        expected = {'token': token, 'path': path, 'group': group, 'crawl': crawl, 'matched_rule': rule, 'prefs': prefs}
        results.append(expected)
        prefix = '(%s %s) ' % (token, path)
        def add(check_id, message):
            findings.append({'check_id': check_id, 'severity': 'error', 'message': prefix + message})
        if stated['group'] != group:
            add('group-select', 'expected group=%r, stated group=%r' % (group, stated['group']))
        if stated['crawl'] != crawl or stated['matched_rule'] != rule:
            add('crawl-match', 'expected crawl=%s matched_rule=%r, stated crawl=%s matched_rule=%r' % (crawl, rule, stated['crawl'], stated['matched_rule']))
        if stated['prefs'] != prefs:
            sp = stated['prefs']
            usage_error = prefs is None or sp is None or (header is None and usages and not any(failures) and set(sp) == set(vocab.categories(version)))
            add('usage-rule' if usage_error else 'pref-parse', 'expected prefs=%s, stated prefs=%s' % (display_prefs(prefs), display_prefs(sp)))
    return results, findings
