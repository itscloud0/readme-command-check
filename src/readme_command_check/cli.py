from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .checks import analyze_readme, render_markdown


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="readme-command-check",
        description="Check README shell commands before users copy broken quickstarts.",
    )
    parser.add_argument(
        "readme",
        nargs="?",
        default="README.md",
        help="README file to inspect. Defaults to README.md.",
    )
    parser.add_argument(
        "--require-section",
        action="append",
        default=[],
        metavar="TEXT",
        help="Require at least one shell command under a matching section. Can be repeated.",
    )
    parser.add_argument(
        "--format",
        choices=("markdown", "json"),
        default="markdown",
        help="Output format. Defaults to markdown.",
    )
    parser.add_argument(
        "--output",
        help="Write output to a file instead of stdout.",
    )
    parser.add_argument(
        "--fail-on",
        choices=("never", "blocker", "warning"),
        default="blocker",
        help="Exit non-zero on blockers or warnings. Defaults to blocker.",
    )
    parser.add_argument(
        "--run",
        action="store_true",
        help="Run non-blocked commands. Only use this on trusted README files.",
    )
    parser.add_argument(
        "--cwd",
        help="Working directory for --run. Defaults to the README parent directory.",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=20.0,
        help="Per-command timeout in seconds for --run. Defaults to 20.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        report = analyze_readme(
            args.readme,
            required_sections=args.require_section,
            run=args.run,
            cwd=args.cwd,
            timeout=args.timeout,
        )
    except ValueError as exc:
        parser.error(str(exc))

    output = report.to_json() if args.format == "json" else render_markdown(report)
    if args.output:
        Path(args.output).write_text(output, encoding="utf-8")
    else:
        sys.stdout.write(output)

    if args.fail_on == "never":
        return 0
    if args.fail_on == "warning" and (report.blocker_count or report.warning_count):
        return 1
    if args.fail_on == "blocker" and report.blocker_count:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
