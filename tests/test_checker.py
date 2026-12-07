from __future__ import annotations
import contextlib
import io
import json
import unittest
from pathlib import Path
from robots_pref_check import robots, vocab
from robots_pref_check.checker import check, validate, InvalidCase
from robots_pref_check.cli import main


EXAMPLE_BOT = 'ExampleBot'


def decision(body, path='/', token=EXAMPLE_BOT, header=None, version='08', status=200):
    case = {'robots': {'status': status, 'body': body}, 'content_usage_header': header, 'queries': [{'token': token, 'path': path}], 'stated': [{'token': token, 'path': path, 'group': '', 'crawl': True, 'matched_rule': None, 'prefs': None}]}
    return check(case, version)[0][0]


def cli(*args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = main(list(args))
        except SystemExit as exc:
            code = exc.code
    return code, out.getvalue(), err.getvalue()


class Checks(unittest.TestCase):
    def test_token_match_case_insensitive_and_merge(self):
        d = decision('User-agent: ExampleBot\nDisallow: /a\nUser-agent: EXAMPLEBOT\nDisallow: /b', '/b', 'exampleBOT')
        self.assertEqual((d['group'], d['crawl']), ('examplebot', False))
        self.assertEqual(decision('User-agent: *\nDisallow: /\nUser-agent: EmptyBot', '/', 'EmptyBot')['group'], 'emptybot')

    def test_star_group_fallback(self):
        self.assertEqual(decision('User-agent: *\nDisallow: /')['group'], '*')

    def test_longest_match_and_allow_tie(self):
        d = decision('User-agent: *\nDisallow: /abc\nAllow: /abc\nDisallow: /ab', '/abc')
        self.assertEqual(d['matched_rule'], 'allow:/abc')

    def test_wildcard_and_dollar(self):
        self.assertTrue(robots.matches(b'/a*b$', b'/axyb'))
        self.assertFalse(robots.matches(b'/a*b$', b'/axybc'))

    def test_robots_txt_always_allowed(self):
        self.assertTrue(decision('User-agent: *\nDisallow: /', '/robots.txt')['crawl'])

    def test_4xx_allows_all_5xx_disallows_all(self):
        self.assertTrue(decision('bad', status=404)['crawl'])
        self.assertFalse(decision('bad', '/robots.txt', status=503)['crawl'])

    def test_attach_example_table(self):
        case = json.loads(Path('samples/clean_case.json').read_text())
        self.assertFalse(any(f['severity'] == 'error' for f in check(case, '08')[1]))

    def test_usage_rule_without_path(self):
        self.assertEqual(decision('User-agent: *\nContent-Usage: train-ai=n')['prefs']['train-ai'], 'n')

    def test_usage_value_ends_at_hash(self):
        self.assertEqual(decision('User-agent: *\nContent-Usage: train-ai=n # comment')['prefs']['train-ai'], 'n')

    def test_identical_paths_most_restrictive(self):
        d = decision('User-agent: *\nContent-Usage: /a train-ai=y\nContent-Usage: /a train-ai=n', '/a')
        self.assertEqual(d['prefs']['train-ai'], 'n')

    def test_vocab_duplicate_keys_all_unknown(self):
        prefs, failed = vocab.parse_usage_prefs(b'train-ai=n, train-ai="n"', '08')
        self.assertFalse(failed)
        self.assertTrue(all(v == 'unknown' for v in prefs.values()))

    def test_parameters_ignored(self):
        self.assertEqual(vocab.parse_usage_prefs(b'train-ai=n; foo=?1', '08')[0]['train-ai'], 'n')
        for suffix in (b'\t', b'\t ', b' \t  '):
            prefs, failed = vocab.parse_usage_prefs(b'train-ai=n' + suffix, '08')
            self.assertTrue(failed)
            self.assertTrue(all(value == 'unknown' for value in prefs.values()))
        prefs, failed = vocab.parse_usage_prefs(b'train-ai=n \t,\t search=y  ', '08')
        self.assertFalse(failed)
        self.assertEqual((prefs['train-ai'], prefs['search']), ('n', 'y'))

    def test_uppercase_key_parse_failure(self):
        self.assertTrue(vocab.parse_usage_prefs(b'Train-ai=n', '08')[1])

    def test_ai_use_only_in_vocab_08(self):
        self.assertNotIn('ai-use', vocab.parse_usage_prefs(b'ai-use=n', '07')[0])
        self.assertEqual(vocab.parse_usage_prefs(b'ai-use=n', '08')[0]['ai-use'], 'n')

    def test_header_and_rule_combine_restrictive(self):
        d = decision('User-agent: *\nContent-Usage: train-ai=y', header='train-ai=n')
        self.assertEqual(d['prefs']['train-ai'], 'n')

    def test_bad_path_exit_2(self):
        self.assertEqual(cli('--vocab', '08', 'tests/fixtures/bad_path.json')[0], 2)

    def test_cli_clean_sample_exit_0(self):
        code, out, _ = cli('--vocab', '08', 'samples/clean_case.json')
        self.assertEqual(code, 0)
        self.assertEqual(out, 'samples/clean_case.json: robots-parse info: ignored non-standard line 6 (sitemap)\n')

    def test_cli_bad_sample_exit_1(self):
        code, out, _ = cli('--vocab', '08', 'samples/bad_case.json')
        self.assertEqual(code, 1)
        for name in ('group-select', 'crawl-match', 'usage-rule', 'pref-parse'):
            self.assertIn(name, out)

    def test_missing_vocab_option_exit_2(self):
        self.assertEqual(cli('samples/clean_case.json')[0], 2)

    def test_missing_case_arg_and_bad_json_exit_2(self):
        self.assertEqual(cli('--vocab', '08')[0], 2)
        self.assertEqual(cli('--vocab', '08', 'tests/fixtures/invalid.json')[0], 2)
        case = json.loads(Path('samples/clean_case.json').read_text())
        case['robots']['body'] = 'a' * 512001
        with self.assertRaises(InvalidCase):
            validate(case)

    def test_percent_encoding_normalization(self):
        self.assertEqual(robots.normalize('/%7e/%2a/a b/é'.encode()), b'/~/%2A/a%20b/%C3%A9')

    def test_ignored_nonstandard_lines_info_exit_0(self):
        self.assertEqual(cli('--vocab', '08', 'samples/clean_case.json')[0], 0)

    def test_cli_json_output_and_verdict_branches(self):
        code, out, _ = cli('--vocab', '08', '--json', 'samples/bad_case.json')
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(out)['error_count'], 4)
        code, out, _ = cli('--vocab', '08', '--json', 'samples/bad_case.json', 'tests/fixtures/invalid.json')
        self.assertEqual((code, out), (2, ''))


if __name__ == '__main__':
    unittest.main()
