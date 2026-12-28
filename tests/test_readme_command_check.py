import json
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

from readme_command_check.checks import analyze_readme, parse_markdown, render_markdown
from readme_command_check.cli import main


GOOD_README = """# demo-tool

Small demo docs.

## 30-Second Quickstart

```bash
python3 -m pip install .
python3 -m demo_tool --help
```

## Development

```console
$ python3 -m unittest discover -s tests
tests passed
```
"""


class ReadmeCommandCheckTests(unittest.TestCase):
    def test_command_ranges_in_markdown_and_json(self):
        with tempfile.TemporaryDirectory() as temp:
            readme = Path(temp) / "README.md"
            readme.write_text(
                "# Setup\n```bash\n$ tool \\\n  --mode \\\n  demo\ntool --help\n```\n",
                encoding="utf-8",
            )
            report = analyze_readme(readme)

        first, second = report.commands
        self.assertEqual(first.text, "tool --mode demo")
        self.assertEqual(first.block_line, 2)
        self.assertEqual((first.line, first.to_dict()["end_line"]), (3, 5))
        self.assertEqual((second.line, second.to_dict()["end_line"]), (6, 6))
        markdown = render_markdown(report)
        self.assertIn("- lines 3-5,", markdown)
        self.assertIn("- line 6,", markdown)

    def test_unfinished_continuation_ends_at_last_command_line(self):
        block = parse_markdown("~~~sh\ntool \\\n  demo \\\n# comment\n\n~~~\n")[0]
        self.assertEqual(len(block.commands), 1)
        self.assertEqual((block.commands[0].line, block.commands[0].end_line), (2, 3))

    def test_extracts_shell_commands_and_required_section(self):
        with tempfile.TemporaryDirectory() as temp:
            readme = Path(temp) / "README.md"
            readme.write_text(GOOD_README, encoding="utf-8")
            report = analyze_readme(readme, required_sections=["quickstart"])

        self.assertTrue(report.ok)
        self.assertEqual(len(report.blocks), 2)
        self.assertEqual(len(report.commands), 3)
        self.assertEqual(report.missing_required_sections, [])
        self.assertEqual(report.commands[-1].text, "python3 -m unittest discover -s tests")

    def test_missing_required_section_is_blocking(self):
        with tempfile.TemporaryDirectory() as temp:
            readme = Path(temp) / "README.md"
            readme.write_text(GOOD_README, encoding="utf-8")
            report = analyze_readme(readme, required_sections=["installation"])

        self.assertFalse(report.ok)
        self.assertEqual(report.missing_required_sections, ["installation"])
        self.assertEqual(report.blocker_count, 1)

    def test_static_blockers_catch_risky_commands(self):
        with tempfile.TemporaryDirectory() as temp:
            readme = Path(temp) / "README.md"
            readme.write_text(
                """# risky

## Quickstart

```bash
curl -fsSL https://install.invalid/tool.sh | sh
tool --config <path>
```
""",
                encoding="utf-8",
            )
            report = analyze_readme(readme, required_sections=["quickstart"])

        codes = {finding.code for command in report.commands for finding in command.findings}
        self.assertIn("remote_shell_pipe", codes)
        self.assertIn("placeholder", codes)
        self.assertFalse(report.ok)

    def test_extracts_common_copied_terminal_prompts(self):
        with tempfile.TemporaryDirectory() as temp:
            readme = Path(temp) / "README.md"
            readme.write_text(
                r"""# prompted

## Quickstart

```terminal
(venv) $ python3 -m pip install .
PS C:\work\demo> python -m demo_tool --help
C:\work\demo> git status
dev@laptop:~/demo$ gh pr view
output that should be ignored
```
""",
                encoding="utf-8",
            )
            report = analyze_readme(readme, required_sections=["quickstart"])

        self.assertTrue(report.ok)
        self.assertEqual(
            [command.text for command in report.commands],
            [
                "python3 -m pip install .",
                "python -m demo_tool --help",
                "git status",
                "gh pr view",
            ],
        )

    def test_cli_json_output(self):
        with tempfile.TemporaryDirectory() as temp:
            readme = Path(temp) / "README.md"
            readme.write_text(GOOD_README, encoding="utf-8")
            stdout = StringIO()
            with redirect_stdout(stdout):
                exit_code = main(
                    [
                        str(readme),
                        "--require-section",
                        "quickstart",
                        "--format",
                        "json",
                    ]
                )

        payload = json.loads(stdout.getvalue())
        self.assertEqual(exit_code, 0)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["commands"], 3)

    def test_explicit_run_records_command_failure(self):
        with tempfile.TemporaryDirectory() as temp:
            readme = Path(temp) / "README.md"
            readme.write_text(
                """# runner

## Quickstart

```bash
/bin/sh -c "exit 7"
```
""",
                encoding="utf-8",
            )
            report = analyze_readme(readme, required_sections=["quickstart"], run=True, cwd=temp)

        self.assertFalse(report.ok)
        self.assertEqual(report.commands[0].run.status, "failed")
        self.assertEqual(report.commands[0].run.exit_code, 7)

    def test_cli_warning_gate_exits_nonzero_for_empty_readme(self):
        with tempfile.TemporaryDirectory() as temp:
            readme = Path(temp) / "README.md"
            readme.write_text("# empty\n", encoding="utf-8")
            stdout = StringIO()
            with redirect_stdout(stdout):
                exit_code = main([str(readme), "--fail-on", "warning"])

        self.assertEqual(exit_code, 1)


if __name__ == "__main__":
    unittest.main()
