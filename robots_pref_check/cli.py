from __future__ import annotations
import argparse
import json
import sys
from .checker import InvalidCase, validate, check


def main(argv=None):
    parser = argparse.ArgumentParser(description='Check synthetic robots preferences offline')
    parser.add_argument('--vocab', required=True, choices=('07', '08'))
    parser.add_argument('--json', action='store_true')
    parser.add_argument('cases', nargs='+')
    args = parser.parse_args(argv)
    cases = []
    try:
        for path in args.cases:
            with open(path, encoding='utf-8') as stream:
                case = json.load(stream)
            validate(case)
            cases.append((path, case))
    except (OSError, UnicodeError, ValueError, RecursionError) as exc:
        print('invalid case: %s' % exc, file=sys.stderr)
        return 2
    files = []
    errors = 0
    for path, case in cases:
        results, findings = check(case, args.vocab)
        errors += sum(f['severity'] == 'error' for f in findings)
        files.append({'file': path, 'results': results, 'findings': findings})
    if args.json:
        print(json.dumps({'vocab': args.vocab, 'files': files, 'error_count': errors}))
    else:
        for file in files:
            for finding in file['findings']:
                print('%s: %s %s: %s' % (file['file'], finding['check_id'], finding['severity'], finding['message']))
    return 1 if errors else 0
