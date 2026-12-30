# dotenv-audit-kit

[![CI](https://github.com/sam34makes/dotenv-audit-kit/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/sam34makes/dotenv-audit-kit/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/sam34makes/dotenv-audit-kit)](https://github.com/sam34makes/dotenv-audit-kit/releases)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](https://github.com/sam34makes/dotenv-audit-kit/blob/main/LICENSE)

Check your `.env` against `.env.example` before your app starts.

A teammate adds a key to `.env.example`, you pull, and your app breaks because your
`.env` does not have it. This command-line tool finds missing, duplicate, and
unexpected keys first. Reports show key names and line numbers, not values
([details](#privacy)). It has no runtime dependencies.

```sh
dotenv-audit --example examples/.env.example --env examples/drift.env --check-empty
```

```text
ERROR env:3 [duplicate-key] APP_HOST: Key is already defined on line 2.
ERROR env [missing-key] APP_PORT: Required key is missing.
WARNING env:5 [unexpected-key] LEGACY_FLAG: Key is not declared in the example file.
ERROR env:4 [empty-value] API_TOKEN: Required key has an empty value.
FAIL: 3 errors, 1 warning.
```

When the files match:

```sh
dotenv-audit --example examples/.env.example --env examples/complete.env
```

```text
PASS: 0 errors, 0 warnings.
```

Both commands use the small files in [`examples/`](https://github.com/sam34makes/dotenv-audit-kit/tree/main/examples).

## Install

You need Python 3.10 or newer.

```sh
python -m pip install dotenv-audit-kit
```

You can also run it as a [pre-commit hook](#use-it-as-a-pre-commit-hook).

## Use it in your project

Commit a `.env.example` that lists the required keys. Keep the real values in a
git-ignored `.env`. Then compare them:

```sh
dotenv-audit
```

To also fail on unexpected keys and empty values:

```sh
dotenv-audit --strict --check-empty
```

| Option | Behavior |
| --- | --- |
| `--example PATH` | Required-key template; defaults to `.env.example` |
| `--env PATH` | File being checked; defaults to `.env` |
| `--strict` | Treat unexpected keys as errors instead of warnings |
| `--check-empty` | Fail when a required key has an empty value |
| `--ignore-key KEY` | Do not report `KEY` as unexpected; repeat for more keys |
| `--allow-missing-env` | Exit 0 with a skip notice when the env file does not exist |
| `--format text\|json` | Report format; defaults to text |
| `--version` | Print the installed version |

Missing keys, duplicate definitions in **either file**, and malformed lines are
always errors. An empty or comment-only template is an error. Values in the
template describe the keys; they are not compared with the target values.

Use `--ignore-key` for variables that intentionally exist only in your local file:

```sh
dotenv-audit --strict --ignore-key DEBUG_TOOLBAR --ignore-key LOCAL_PROXY
```

It matches the exact, case-sensitive key name and hides only the unexpected-key
finding. Malformed lines and duplicate definitions are still errors, and a key
that is also declared in the example file stays required. Pass only the name: an
invalid name such as `KEY=value` is a usage error that does not repeat your input.

| Exit code | Meaning |
| --- | --- |
| 0 | No errors (warnings are allowed) |
| 1 | The audit found errors |
| 2 | A file could not be read, or an option is wrong |

Reports go to stdout. In text mode, file errors go to stderr; with `--format json`
they go to stdout as JSON. Wrong options always print plain text.

## Use it as a pre-commit hook

[pre-commit](https://pre-commit.com) can install the CLI straight from this
repository. Add this to `.pre-commit-config.yaml`:

```yaml
repos:
  - repo: https://github.com/sam34makes/dotenv-audit-kit
    rev: v0.3.1
    hooks:
      - id: dotenv-audit
        args: [--allow-missing-env]
```

Pin `rev` to a release tag or commit SHA, not a branch name. `pre-commit autoupdate`
moves it to the newest tag. The hook always checks `.env` against `.env.example`; for
other paths, pass `--env` and `--example` in `args`.

`--allow-missing-env` keeps the hook from blocking commits on machines or CI
runners that have no `.env`. The example file is still checked: a missing, empty or
malformed `.env.example`, or one with duplicate keys, fails. So do an unreadable
`.env` and any audit error.

The most useful moment to run it is often right after `git pull`, when a
teammate has added a key to `.env.example` that your `.env` does not have yet:

```sh
pre-commit install --hook-type pre-commit --hook-type post-merge --hook-type post-checkout
```

Post-merge and post-checkout hooks cannot undo the pull; they print the
findings so you can fix `.env` before starting the app.

## JSON for CI

```json
{
  "schema_version": 1,
  "ok": false,
  "summary": {"errors": 1, "warnings": 0},
  "findings": [
    {
      "code": "missing-key",
      "severity": "error",
      "source": "env",
      "message": "Required key is missing.",
      "key": "API_TOKEN",
      "line": null
    }
  ]
}
```

With `--allow-missing-env` and no env file, the report is
`{"schema_version": 1, "ok": true, "skipped": {"source": "env", "reason": "not-found", ...}, ...}`
with an empty `findings` list.

An unreadable file produces `{"schema_version": 1, "ok": false, "error": {...}}`
with error fields `code`, `source`, and `message`, and exits with 2.
The [CI workflow](https://github.com/sam34makes/dotenv-audit-kit/blob/main/.github/workflows/ci.yml) runs a successful audit, a deliberate
failure, unit tests, type checks, lint, and a package build.

## Supported syntax

- ASCII identifier keys: letters or `_` first, then letters, digits, or `_`.
- `KEY=value`, optional whitespace around `=`, and optional `export KEY=value`.
- Blank lines, full-line `#` comments, UTF-8 BOM, and CRLF line endings.
- Single-line single/double quoted values, including escaped quotes.
- An unquoted `#` starts a comment at the beginning of a value or after
  whitespace. `KEY=abc#fragment` retains a nonempty value.
- An empty assignment, `''`, or `""` is empty. Quoted whitespace is nonempty.

This is a deliberately limited dotenv dialect, not a shell interpreter.
Multiline quoted values are unsupported. A syntax error stops parsing the
remainder of that file, so later value content cannot become reported keys.
If either file has a syntax error, comparisons are skipped until it is fixed;
missing and unexpected keys cannot be determined reliably from partial input.
Variable interpolation and shell expressions are treated as literal text;
they are never expanded or executed. Values are not type-checked, compared,
or checked for whether a credential works.

## Privacy

The CLI makes no network calls, changes no files, and never includes values or
raw source lines in reports. Files are read into memory for parsing; returned
objects retain only key names, line numbers, and emptiness metadata. Key names
can still reveal application details. This is not a secret scanner.

One case to know about: if part of an unquoted secret slips onto its own line and
looks like `text=`, that text is read as a key name and printed. Lines ending in
`==`, as padded base64 often does, are rejected without printing them. Keep values
on one line, in quotes.

## Similar tools

- [dotenv-linter](https://github.com/dotenv-linter/dotenv-linter) (Rust) checks and
  fixes style problems in `.env` files, and its `diff` command lists keys missing
  between files. Choose it if you want a linter with automatic fixes.
- [dotenv-safe](https://github.com/rolodato/dotenv-safe) (Node.js) checks for missing
  variables while your app starts, including variables set outside `.env`.

This tool is for a check before the app starts, in projects that already have
Python. It compares both files in one run, returns versioned JSON, and never changes
your files.

## Develop and contribute

```sh
git clone https://github.com/sam34makes/dotenv-audit-kit.git
cd dotenv-audit-kit
python -m pip install -e '.[dev]'
python -m unittest discover -s tests -v
ruff check .
ruff format --check .
mypy
python -m build
```

See [CONTRIBUTING.md](https://github.com/sam34makes/dotenv-audit-kit/blob/main/CONTRIBUTING.md),
[ROADMAP.md](https://github.com/sam34makes/dotenv-audit-kit/blob/main/ROADMAP.md), and
[SECURITY.md](https://github.com/sam34makes/dotenv-audit-kit/blob/main/SECURITY.md).
Small bug reports with fake input files are welcome.

This is an alpha, so options may still change; see the [changelog](https://github.com/sam34makes/dotenv-audit-kit/blob/main/CHANGELOG.md).
Maintained by [sam34makes](https://github.com/sam34makes).

## License

[MIT](https://github.com/sam34makes/dotenv-audit-kit/blob/main/LICENSE).
