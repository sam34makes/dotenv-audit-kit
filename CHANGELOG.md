# Changelog

## 0.3.1 — 2026-12-29

- First release on PyPI: `python -m pip install dotenv-audit-kit`. The tool itself
  works the same as 0.3.0.

## 0.3.0 — 2026-12-28

- Add a repeatable `--ignore-key KEY` (and `ignore_keys` in `audit()`) for
  intentional local-only variables. It hides only the `unexpected-key` finding;
  a key declared in the example file stays required.
- **Changed:** `--allow-missing-env` still checks the example file when there is no
  env file. An empty or malformed example, or one with duplicate keys, now exits 1
  instead of being skipped.
- **Changed:** a line whose value is only `=`, such as `KEY==`, is now an invalid
  line. It is usually a stray piece of a base64 value, so its text is not printed.
- Show actionable, path-free messages when the env or example file is missing.
- Test the README example commands against their documented output.

## 0.2.0 — 2026-11-28

- Add a `dotenv-audit` pre-commit hook (`.pre-commit-hooks.yaml`), tested in CI
  against a real pre-commit install, including post-merge/post-checkout usage docs.
- Add `--allow-missing-env`: exit 0 with a skip notice (text or JSON) when the
  env file does not exist. Other read errors and a missing example still exit 2.

## 0.1.0 — 2026-11-17

Initial alpha: dotenv key comparison, duplicate and syntax checks, optional
strict/empty checks, text and JSON output, and an installable Python CLI.
