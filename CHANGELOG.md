# Changelog

## Unreleased

- Show actionable, path-free messages when the env or example file is missing.

## 0.2.0 — 2026-11-28

- Add a `dotenv-audit` pre-commit hook (`.pre-commit-hooks.yaml`), tested in CI
  against a real pre-commit install, including post-merge/post-checkout usage docs.
- Add `--allow-missing-env`: exit 0 with a skip notice (text or JSON) when the
  env file does not exist. Other read errors and a missing example still exit 2.

## 0.1.0 — 2026-11-17

Initial alpha: dotenv key comparison, duplicate and syntax checks, optional
strict/empty checks, text and JSON output, and an installable Python CLI.
