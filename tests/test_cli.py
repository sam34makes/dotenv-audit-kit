import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from dotenv_audit import __version__

REPO = Path(__file__).resolve().parents[1]


def run_cli(cwd, *args):
    environment = os.environ.copy()
    environment["PYTHONPATH"] = str(REPO / "src")
    environment["PYTHONIOENCODING"] = "utf-8"
    return subprocess.run(
        [sys.executable, "-m", "dotenv_audit", *args],
        cwd=cwd,
        env=environment,
        capture_output=True,
        encoding="utf-8",  # Also turns Windows CRLF output into LF.
        check=False,
    )


class CliTests(unittest.TestCase):
    def test_invalid_key_cannot_expose_multiline_content_in_either_format(self):
        self.env_file.write_text('BAD.KEY="first\nVALUE_FRAGMENT=second\n"', encoding="utf-8")
        for output_format in ("text", "json"):
            result = self.run_cli("--format", output_format)
            self.assertEqual(result.returncode, 1)
            self.assertNotIn("VALUE_FRAGMENT", result.stdout + result.stderr)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.example = self.root / ".env.example"
        self.env_file = self.root / ".env"
        self.example.write_text("HOST=localhost\nTOKEN=\n", encoding="utf-8")
        self.env_file.write_text("HOST=prod\nTOKEN=very-secret-value\n", encoding="utf-8")

    def run_cli(self, *args):
        return run_cli(self.root, *args)

    def test_defaults_pass_and_never_print_values(self):
        result = self.run_cli()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("PASS", result.stdout)
        self.assertNotIn("very-secret-value", result.stdout + result.stderr)

    def test_missing_duplicate_and_empty_keys_fail(self):
        self.env_file.write_text("TOKEN=\nTOKEN=secret\n", encoding="utf-8")
        result = self.run_cli("--check-empty")
        self.assertEqual(result.returncode, 1)
        for code in ("duplicate-key", "missing-key", "empty-value"):
            self.assertIn(code, result.stdout)
        self.assertNotIn("secret", result.stdout + result.stderr)

    def test_json_schema_and_strict_mode(self):
        self.env_file.write_text("HOST=prod\nTOKEN=secret\nEXTRA=private", encoding="utf-8")
        result = self.run_cli("--format", "json", "--strict")
        self.assertEqual(result.returncode, 1)
        data = json.loads(result.stdout)
        self.assertEqual(data["schema_version"], 1)
        self.assertFalse(data["ok"])
        self.assertEqual(data["summary"], {"errors": 1, "warnings": 0})
        self.assertEqual(data["findings"][0]["key"], "EXTRA")
        self.assertNotIn("private", result.stdout + result.stderr)
        self.assertFalse(result.stderr)

    def test_warnings_do_not_fail(self):
        self.env_file.write_text("HOST=x\nTOKEN=x\nEXTRA=x", encoding="utf-8")
        result = self.run_cli()
        self.assertEqual(result.returncode, 0)
        self.assertIn("WARNING", result.stdout)

    def test_ignore_key_is_repeatable_in_default_and_strict_mode(self):
        self.env_file.write_text("HOST=x\nTOKEN=x\nONE=x\nTWO=x\n", encoding="utf-8")
        for mode in ([], ["--strict"]):
            with self.subTest(mode=mode):
                result = self.run_cli(*mode, "--ignore-key", "ONE", "--ignore-key=TWO")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout, "PASS: 0 errors, 0 warnings.\n")

    def test_ignore_key_leaves_the_json_schema_unchanged(self):
        self.env_file.write_text("HOST=x\nTOKEN=x\nEXTRA=x\n", encoding="utf-8")
        result = self.run_cli("--format", "json", "--ignore-key", "EXTRA")
        self.assertEqual(
            json.loads(result.stdout),
            {
                "schema_version": 1,
                "ok": True,
                "summary": {"errors": 0, "warnings": 0},
                "findings": [],
            },
        )

    def test_invalid_ignore_key_is_a_usage_error_that_does_not_echo_it(self):
        for argument in (
            "EXTRA=hunter2",
            "hunter2-key",
            "2hunter2",
            "hunter2 ",
            "hunter2\n",
            "hunter2É",
            "-hunter2",
            "",
        ):
            for args in (["--ignore-key", argument], [f"--ignore-key={argument}"]):
                with self.subTest(args=args):
                    result = self.run_cli(*args)
                    self.assertEqual(result.returncode, 2)
                    self.assertIn("argument --ignore-key: expected ", result.stderr)
                    self.assertNotIn("hunter2", result.stdout + result.stderr)

    def test_allow_missing_env_still_checks_the_example(self):
        self.env_file.unlink(missing_ok=True)
        for example, code in (
            ("HOST=\nHOST=\n", "duplicate-key"),
            ("HOST=\nnot an assignment\n", "invalid-line"),
            ("# no keys\n", "empty-example"),
        ):
            with self.subTest(code=code):
                self.example.write_text(example, encoding="utf-8")
                result = self.run_cli("--allow-missing-env", "--format", "json")
                self.assertEqual(result.returncode, 1)
                report = json.loads(result.stdout)
                self.assertFalse(report["ok"])
                self.assertEqual([f["code"] for f in report["findings"]], [code])
                self.assertEqual(self.run_cli("--allow-missing-env").returncode, 1)

    def test_missing_input_returns_two_with_json_error(self):
        self.env_file.unlink()
        result = self.run_cli("--format", "json")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(json.loads(result.stdout)["error"]["code"], "input-error")
        self.assertFalse(result.stderr)

    def test_missing_env_and_example_messages_are_actionable_and_path_free(self):
        cases = (
            (
                "env",
                ("--env", str(self.root / "private-env-path")),
                "Env file not found. Create it from the example file, or use --env PATH.",
            ),
            (
                "example",
                ("--example", str(self.root / "private-example-path")),
                "Example file not found. Create it, or use --example PATH.",
            ),
        )
        for source, path_args, message in cases:
            for output_format in ("text", "json"):
                with self.subTest(source=source, output_format=output_format):
                    result = self.run_cli(*path_args, "--format", output_format)
                    self.assertEqual(result.returncode, 2)
                    self.assertNotIn(path_args[1], result.stdout + result.stderr)
                    if output_format == "json":
                        data = json.loads(result.stdout)
                        self.assertEqual(
                            data["error"],
                            {"code": "input-error", "source": source, "message": message},
                        )
                        self.assertFalse(result.stderr)
                    else:
                        self.assertEqual(
                            result.stderr, f"ERROR [{source}] [input-error]: {message}\n"
                        )
                        self.assertFalse(result.stdout)

    def test_allow_missing_env_skips_only_a_missing_env_file(self):
        self.env_file.unlink()
        result = self.run_cli("--allow-missing-env")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("SKIP", result.stdout)
        data = json.loads(self.run_cli("--allow-missing-env", "--format", "json").stdout)
        self.assertTrue(data["ok"])
        self.assertEqual(data["skipped"]["reason"], "not-found")
        self.assertEqual(data["findings"], [])

    def test_allow_missing_env_still_requires_the_example(self):
        self.example.unlink()
        result = self.run_cli("--allow-missing-env")
        self.assertEqual(result.returncode, 2)
        self.assertIn("[example] [input-error]", result.stderr)

    def test_allow_missing_env_does_not_hide_unreadable_env(self):
        result = self.run_cli("--allow-missing-env", "--env", str(self.root))
        self.assertEqual(result.returncode, 2)
        self.assertIn("input-error", result.stderr)

    def test_allow_missing_env_still_audits_an_existing_env(self):
        self.env_file.write_text("HOST=x\n", encoding="utf-8")
        result = self.run_cli("--allow-missing-env")
        self.assertEqual(result.returncode, 1)
        self.assertIn("missing-key", result.stdout)

    def test_invalid_utf8_does_not_leak_bytes(self):
        self.env_file.write_bytes(b"TOKEN=very-secret-value\xff")
        result = self.run_cli()
        self.assertEqual(result.returncode, 2)
        self.assertNotIn("very-secret-value", result.stdout + result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_input_directory_is_handled(self):
        result = self.run_cli("--env", str(self.root))
        self.assertEqual(result.returncode, 2)
        self.assertIn("input-error", result.stderr)

    def test_explicit_paths_and_bom_crlf(self):
        other = self.root / "sample.env"
        other.write_bytes(b"\xef\xbb\xbfHOST=x\r\nTOKEN=y\r\n")
        result = self.run_cli("--env", str(other), "--example", str(self.example))
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_invalid_assignment_is_value_free_in_both_formats(self):
        self.env_file.write_text('HOST=x\nTOKEN="very-secret-value\n', encoding="utf-8")
        for output_format in ("text", "json"):
            result = self.run_cli("--format", output_format)
            self.assertEqual(result.returncode, 1)
            self.assertNotIn("very-secret-value", result.stdout + result.stderr)

    def test_input_is_never_executed(self):
        marker = self.root / "must-not-exist"
        self.env_file.write_text(f"HOST=$(touch {marker})\nTOKEN=${{HOME}}", encoding="utf-8")
        result = self.run_cli()
        self.assertEqual(result.returncode, 0)
        self.assertFalse(marker.exists())

    def test_empty_template_fails(self):
        self.example.write_text("", encoding="utf-8")
        result = self.run_cli()
        self.assertEqual(result.returncode, 1)
        self.assertIn("empty-example", result.stdout)

    def test_help_version_and_usage(self):
        self.assertEqual(self.run_cli("--help").returncode, 0)
        self.assertIn(__version__, self.run_cli("--version").stdout)
        self.assertEqual(self.run_cli("--format", "unsupported").returncode, 2)


class ReadmeTests(unittest.TestCase):
    def test_example_commands_print_the_documented_output(self):
        readme = (REPO / "README.md").read_text(encoding="utf-8")
        examples = re.findall(
            r"^dotenv-audit ([^\n]+)\n```\n\n```text\n(.*?)^```$", readme, re.MULTILINE | re.DOTALL
        )
        # Every text block must be matched, so a new or reformatted one cannot go unchecked.
        self.assertEqual(len(examples), readme.count("```text"))
        exit_codes = {}
        for arguments, documented in examples:
            with self.subTest(arguments=arguments):
                result = run_cli(REPO, *shlex.split(arguments))
                exit_codes[arguments] = result.returncode
                self.assertEqual(result.stdout, documented)
                self.assertEqual(result.stderr, "")
        self.assertEqual(
            exit_codes,
            {
                "--example examples/.env.example --env examples/complete.env": 0,
                "--example examples/.env.example --env examples/drift.env --check-empty": 1,
            },
        )


class VersionTests(unittest.TestCase):
    def test_package_and_project_versions_match(self):
        pyproject = (REPO / "pyproject.toml").read_text("utf-8")
        match = re.search(r'^version = "([^"]+)"$', pyproject, re.MULTILINE)
        self.assertIsNotNone(match)
        assert match is not None
        self.assertEqual(match.group(1), __version__)

    def test_readme_pins_the_current_version(self):
        readme = (REPO / "README.md").read_text(encoding="utf-8")
        pins = re.findall(r"(?:dotenv-audit-kit@|rev: )v([0-9.]+)", readme)
        self.assertEqual(pins, [__version__, __version__])


if __name__ == "__main__":
    unittest.main()
