# Roadmap

## Shipped in 0.1.0

- Local key comparison, duplicate detection, and safe parse errors.
- Optional strict and required-empty checks.
- Versioned JSON reports and stable exit codes.
- CLI, package build, examples, tests, and cross-platform CI.

## Shipped in 0.2.0

- pre-commit hook definition (`dotenv-audit`), exercised in CI by a real
  pre-commit installation.
- `--allow-missing-env` so the hook can skip machines without a `.env`.

## Shipped in 0.3.0

- Repeatable `--ignore-key` flag for intentional local-only variables. Ignored
  keys do not hide malformed lines or duplicate definitions.
- `--allow-missing-env` checks the example file even without a `.env`.
- Clearer messages for a missing env or example file.

## Shipped in 0.3.1

- First release on PyPI, installed and tested from both the wheel and the source
  distribution.

## Candidates for the next release

- Add fixture-based compatibility tests against common dotenv conventions,
  documenting differences before extending the parser.

## Before 1.0

- Collect feedback from real projects.
- Confirm the supported syntax and JSON contract, so they can stay stable.

Feedback determines priorities. This file is a set of proposed improvements,
not a promise of dates or adoption.
