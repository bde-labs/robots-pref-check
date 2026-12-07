# robots-pref-check

Catch wrong crawler decisions: recompute which robots.txt group, rule and AI-usage preference applies to each bot and path.

[![Checks](https://github.com/bde-labs/robots-pref-check/actions/workflows/checks.yml/badge.svg)](https://github.com/bde-labs/robots-pref-check/actions/workflows/checks.yml) ![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue) ![Zero Dependencies](https://img.shields.io/badge/dependencies-none-brightgreen) ![MIT License](https://img.shields.io/badge/license-MIT-green)

## Quickstart

Run directly with `uvx` or install with `pipx` (Python 3.9+, zero dependencies):

```sh
# Run without installing
uvx --from git+https://github.com/bde-labs/robots-pref-check robots-pref-check --vocab 08 path/to/case.json

# Or install as a CLI command
pipx install git+https://github.com/bde-labs/robots-pref-check
robots-pref-check --vocab 08 path/to/case.json

# Or clone the repository and run the module on the bundled synthetic samples
git clone https://github.com/bde-labs/robots-pref-check.git && cd robots-pref-check
python3 -B -m robots_pref_check --vocab 08 samples/clean_case.json
python3 -B -m robots_pref_check --vocab 08 samples/bad_case.json
bash check
```

Output of `python3 -B -m robots_pref_check --vocab 08 samples/bad_case.json` (exit code 1):

```text
samples/bad_case.json: group-select error: (OtherBot /never/test) expected group='*', stated group='otherbot'
samples/bad_case.json: crawl-match error: (OtherBot /never/test) expected crawl=False matched_rule='disallow:/never/', stated crawl=True matched_rule='allow:/'
samples/bad_case.json: usage-rule error: (OtherBot /never/test) expected prefs=N/A, stated prefs={train-ai=n, ai-use=unknown, search=y}
samples/bad_case.json: pref-parse error: (OtherBot /ai-ok/test) expected prefs={train-ai=n, ai-use=unknown, search=y}, stated prefs={train-ai=y, ai-use=unknown, search=y}
```

Check synthetic robots.txt examples and stated crawler decisions offline with Python 3.9 or newer. No network access or external packages are needed.

```
python3 -B -m robots_pref_check --vocab 08 samples/clean_case.json
python3 -B -m robots_pref_check --vocab 08 --json samples/bad_case.json
bash check
```

Choose vocabulary `07` or `08`. Each JSON case supplies `robots` (a status and body, or null), an optional `content_usage_header`, a nonempty `queries` list of token and path objects, and a matching `stated` list. Each statement includes token, path, group, crawl, matched_rule, and prefs. Preferences are null when crawling is denied. The JSON output includes expected decisions and findings. Exit status 0 means no errors, 1 means mismatched decisions, and 2 means invalid input.

`draft-ietf-aipref-vocab-07`, `draft-ietf-aipref-vocab-08`, and `draft-ietf-aipref-attach-05` are IETF Internet-Drafts, works in progress that may change before becoming RFCs. `draft-ietf-aipref-attach-05` cites `vocab-07` and refers to a non-existent Section 7.1 for conflict resolution; preference combining is actually Section 5.1 in both `vocab-07` and `vocab-08`.

Robots.txt and Content-Usage state preferences or requests. They are not access control or security enforcement. This tool checks synthetic examples offline and is not legal advice.

## Contributing

Bug reports, new synthetic cases and rule corrections that cite RFC 9309 or the IETF aipref drafts are welcome.
Open an issue at https://github.com/bde-labs/robots-pref-check/issues or start a thread at https://github.com/bde-labs/robots-pref-check/discussions.
Run `bash check` before you send a pull request; it must exit 0.
