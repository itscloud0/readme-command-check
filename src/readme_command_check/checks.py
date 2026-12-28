from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable


SHELL_LANGUAGES = {"bash", "sh", "shell", "zsh", "console", "terminal"}


@dataclass
class Finding:
    severity: str
    code: str
    message: str

    def to_dict(self) -> dict[str, str]:
        return {
            "severity": self.severity,
            "code": self.code,
            "message": self.message,
        }


@dataclass
class RunResult:
    status: str
    exit_code: int | None = None
    stdout: str = ""
    stderr: str = ""

    def to_dict(self) -> dict[str, object]:
        return {
            "status": self.status,
            "exit_code": self.exit_code,
            "stdout": self.stdout,
            "stderr": self.stderr,
        }


@dataclass
class CommandCheck:
    text: str
    line: int
    section: str
    block_line: int
    language: str
    findings: list[Finding] = field(default_factory=list)
    run: RunResult | None = None
    end_line: int | None = None

    @property
    def has_blocker(self) -> bool:
        return any(finding.severity == "blocker" for finding in self.findings)

    @property
    def has_warning(self) -> bool:
        return any(finding.severity == "warning" for finding in self.findings)

    @property
    def status(self) -> str:
        if self.has_blocker:
            return "blocker"
        if self.has_warning:
            return "warning"
        return "pass"

    def to_dict(self) -> dict[str, object]:
        return {
            "text": self.text,
            "line": self.line,
            "end_line": self.end_line if self.end_line is not None else self.line,
            "section": self.section,
            "block_line": self.block_line,
            "language": self.language,
            "status": self.status,
            "findings": [finding.to_dict() for finding in self.findings],
            "run": self.run.to_dict() if self.run else None,
        }


@dataclass
class CommandBlock:
    line: int
    section: str
    language: str
    commands: list[CommandCheck]

    def to_dict(self) -> dict[str, object]:
        return {
            "line": self.line,
            "section": self.section,
            "language": self.language,
            "commands": [command.to_dict() for command in self.commands],
        }


@dataclass
class Report:
    path: str
    blocks: list[CommandBlock]
    required_sections: list[str]
    missing_required_sections: list[str]
    warnings: list[Finding] = field(default_factory=list)

    @property
    def commands(self) -> list[CommandCheck]:
        return [command for block in self.blocks for command in block.commands]

    @property
    def blocker_count(self) -> int:
        command_blockers = sum(
            1
            for command in self.commands
            for finding in command.findings
            if finding.severity == "blocker"
        )
        return command_blockers + len(self.missing_required_sections)

    @property
    def warning_count(self) -> int:
        command_warnings = sum(
            1
            for command in self.commands
            for finding in command.findings
            if finding.severity == "warning"
        )
        return command_warnings + len(self.warnings)

    @property
    def ok(self) -> bool:
        return self.blocker_count == 0

    def to_dict(self) -> dict[str, object]:
        return {
            "path": self.path,
            "ok": self.ok,
            "shell_blocks": len(self.blocks),
            "commands": len(self.commands),
            "blockers": self.blocker_count,
            "warnings": self.warning_count,
            "required_sections": self.required_sections,
            "missing_required_sections": self.missing_required_sections,
            "global_warnings": [warning.to_dict() for warning in self.warnings],
            "blocks": [block.to_dict() for block in self.blocks],
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2, sort_keys=True) + "\n"


def analyze_readme(
    readme_path: str | Path,
    required_sections: Iterable[str] = (),
    run: bool = False,
    cwd: str | Path | None = None,
    timeout: float = 20.0,
) -> Report:
    path = Path(readme_path)
    if not path.exists():
        raise ValueError(f"README file not found: {path}")
    if not path.is_file():
        raise ValueError(f"README path is not a file: {path}")

    text = path.read_text(encoding="utf-8")
    blocks = parse_markdown(text)
    required = [section.strip().lower() for section in required_sections if section.strip()]
    missing = find_missing_required_sections(blocks, required)
    warnings: list[Finding] = []
    if not blocks:
        warnings.append(
            Finding(
                "warning",
                "no_shell_blocks",
                "No shell command fences were found in the README.",
            )
        )

    report = Report(
        path=str(path),
        blocks=blocks,
        required_sections=required,
        missing_required_sections=missing,
        warnings=warnings,
    )
    if run:
        run_commands(report, cwd=Path(cwd) if cwd else path.parent, timeout=timeout)
    return report


def parse_markdown(text: str) -> list[CommandBlock]:
    lines = text.splitlines()
    headings: list[tuple[int, str]] = []
    blocks: list[CommandBlock] = []
    in_fence = False
    collect_shell = False
    fence_char = ""
    fence_len = 0
    fence_line = 0
    fence_lang = ""
    fence_section = "top"
    collected: list[tuple[int, str]] = []

    for line_number, line in enumerate(lines, start=1):
        if not in_fence:
            heading = re.match(r"^(#{1,6})\s+(.+?)\s*$", line)
            if heading:
                level = len(heading.group(1))
                title = heading.group(2).strip()
                headings = [item for item in headings if item[0] < level]
                headings.append((level, title))
                continue

            opening = re.match(r"^ {0,3}(`{3,}|~{3,})\s*([A-Za-z0-9_-]*)?.*$", line)
            if opening:
                marker = opening.group(1)
                language = (opening.group(2) or "").lower()
                in_fence = True
                collect_shell = is_shell_language(language)
                fence_char = marker[0]
                fence_len = len(marker)
                fence_line = line_number
                fence_lang = language or "plain"
                fence_section = " > ".join(title for _, title in headings) or "top"
                collected = []
            continue

        closing = re.match(rf"^ {{0,3}}{re.escape(fence_char) * fence_len}+\s*$", line)
        if closing:
            if collect_shell:
                commands = [
                    CommandCheck(
                        text=command_text,
                        line=command_line,
                        end_line=end_line,
                        section=fence_section,
                        block_line=fence_line,
                        language=fence_lang,
                        findings=check_command(command_text),
                    )
                    for command_line, end_line, command_text in _command_ranges(collected, fence_lang)
                ]
                blocks.append(
                    CommandBlock(
                        line=fence_line,
                        section=fence_section,
                        language=fence_lang,
                        commands=commands,
                    )
                )
            in_fence = False
            collect_shell = False
            collected = []
            continue

        if collect_shell:
            collected.append((line_number, line))

    return blocks


def is_shell_language(language: str) -> bool:
    if not language:
        return False
    return language.lower().split()[0] in SHELL_LANGUAGES


def extract_commands(lines: list[tuple[int, str]], language: str) -> list[tuple[int, str]]:
    return [(start, text) for start, _, text in _command_ranges(lines, language)]


def _command_ranges(lines: list[tuple[int, str]], language: str) -> Iterable[tuple[int, int, str]]:
    pending = ""
    pending_line = 0
    end_line = 0
    console_mode = language in {"console", "terminal"}

    for line_number, raw_line in lines:
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        prompted = strip_prompt(stripped)
        if console_mode and prompted == stripped and not looks_like_command(stripped):
            continue
        command = prompted
        if not command:
            continue
        if pending:
            pending = f"{pending} {command}"
        else:
            pending = command
            pending_line = line_number
        end_line = line_number
        if pending.endswith("\\"):
            pending = pending[:-1].rstrip()
            continue
        yield pending_line, end_line, pending.strip()
        pending = ""
        pending_line = 0

    if pending:
        yield pending_line, end_line, pending.strip()


def strip_prompt(line: str) -> str:
    prompt_patterns = (
        r"^(?:\([^)]+\)\s*)?[$%>]\s+(.+)$",
        r"^PS(?:\s+[^>]+)?>\s+(.+)$",
        r"^[A-Za-z]:\\[^>]*>\s+(.+)$",
        r"^[^@\s]+@[^:\s]+:[^\n$%>]*[$%>]\s+(.+)$",
    )
    for pattern in prompt_patterns:
        match = re.match(pattern, line)
        if match:
            return match.group(1).strip()
    return line


def looks_like_command(line: str) -> bool:
    first = line.split(maxsplit=1)[0]
    return any(
        first == prefix or first.startswith(prefix + "-")
        for prefix in (
            "python",
            "pip",
            "uv",
            "npm",
            "pnpm",
            "yarn",
            "node",
            "git",
            "gh",
            "make",
            "cargo",
            "go",
            "readme",
        )
    )


def check_command(command: str) -> list[Finding]:
    lower = command.lower()
    findings: list[Finding] = []

    if re.search(r"<[^>\s]+>", command):
        findings.append(
            Finding(
                "blocker",
                "placeholder",
                "Command contains an angle-bracket placeholder.",
            )
        )
    if re.search(r"\byour[-_][a-z0-9_-]+\b", lower):
        findings.append(
            Finding(
                "blocker",
                "placeholder",
                "Command contains a user-replaced placeholder.",
            )
        )
    if re.search(r"\bexample\.(?:com|org|net)\b", lower):
        findings.append(
            Finding(
                "blocker",
                "placeholder_domain",
                "Command contains a reserved placeholder domain.",
            )
        )
    if re.search(r"\b[A-Z0-9_]*(?:TOKEN|SECRET|PASSWORD|API_KEY)[A-Z0-9_]*\b", command):
        findings.append(
            Finding(
                "blocker",
                "secret_placeholder",
                "Command appears to contain a credential placeholder.",
            )
        )
    if re.search(r"\brm\s+-[^\n]*r[^\n]*f[^\n]*/", lower):
        findings.append(
            Finding(
                "blocker",
                "destructive_command",
                "Command looks destructive and should not be copy-paste quickstart material.",
            )
        )
    if re.search(r"\bsudo\b", lower):
        findings.append(
            Finding(
                "blocker",
                "privileged_command",
                "Command requires elevated privileges.",
            )
        )
    if re.search(r"\b(?:curl|wget)\b.+\|\s*(?:sh|bash)\b", lower):
        findings.append(
            Finding(
                "blocker",
                "remote_shell_pipe",
                "Command pipes a downloaded script into a shell.",
            )
        )
    if re.search(r"\b(?:npm|pnpm|yarn)\s+publish\b", lower):
        findings.append(
            Finding(
                "blocker",
                "publish_command",
                "Command publishes a package and should not run in docs checks.",
            )
        )
    if re.search(r"\bgit\s+push\b.+--force", lower):
        findings.append(
            Finding(
                "blocker",
                "force_push",
                "Command force-pushes git history.",
            )
        )
    if "..." in command:
        findings.append(
            Finding(
                "warning",
                "ellipsis",
                "Command contains an ellipsis and is unlikely to run as written.",
            )
        )
    if command.endswith("|"):
        findings.append(
            Finding(
                "warning",
                "trailing_pipe",
                "Command ends with a pipe.",
            )
        )
    return findings


def find_missing_required_sections(blocks: list[CommandBlock], required_sections: list[str]) -> list[str]:
    sections_with_commands = {
        block.section.lower()
        for block in blocks
        if block.commands
    }
    missing: list[str] = []
    for required in required_sections:
        if not any(required in section for section in sections_with_commands):
            missing.append(required)
    return missing


def run_commands(report: Report, cwd: Path, timeout: float) -> None:
    for command in report.commands:
        if command.has_blocker:
            command.run = RunResult(status="skipped")
            continue
        try:
            completed = subprocess.run(
                command.text,
                cwd=str(cwd),
                shell=True,
                executable="/bin/sh",
                text=True,
                capture_output=True,
                timeout=timeout,
            )
        except subprocess.TimeoutExpired as exc:
            command.run = RunResult(
                status="timeout",
                stdout=exc.stdout or "",
                stderr=exc.stderr or "",
            )
            command.findings.append(
                Finding(
                    "blocker",
                    "run_timeout",
                    f"Command timed out after {timeout:g} seconds.",
                )
            )
            continue

        command.run = RunResult(
            status="passed" if completed.returncode == 0 else "failed",
            exit_code=completed.returncode,
            stdout=completed.stdout,
            stderr=completed.stderr,
        )
        if completed.returncode != 0:
            command.findings.append(
                Finding(
                    "blocker",
                    "run_failed",
                    f"Command exited with status {completed.returncode}.",
                )
            )


def render_markdown(report: Report) -> str:
    status = "pass" if report.ok else "fail"
    lines = [
        "# readme-command-check report",
        "",
        f"- README: `{report.path}`",
        f"- Status: `{status}`",
        f"- Shell command blocks: `{len(report.blocks)}`",
        f"- Commands: `{len(report.commands)}`",
        f"- Blockers: `{report.blocker_count}`",
        f"- Warnings: `{report.warning_count}`",
        "",
    ]

    if report.required_sections:
        lines.append("## Required Sections")
        for section in report.required_sections:
            section_status = "missing" if section in report.missing_required_sections else "found"
            lines.append(f"- `{section}`: {section_status}")
        lines.append("")

    if report.warnings:
        lines.append("## Global Warnings")
        for warning in report.warnings:
            lines.append(f"- [{warning.severity}] {warning.message}")
        lines.append("")

    lines.append("## Commands")
    if not report.commands:
        lines.append("- No shell commands found.")
    for command in report.commands:
        location = f"line {command.line}"
        if command.end_line is not None and command.end_line != command.line:
            location = f"lines {command.line}-{command.end_line}"
        lines.append(
            f"- {location}, `{command.status}`, section `{command.section}`: `{command.text}`"
        )
        if command.run:
            lines.append(f"  - run: `{command.run.status}`")
        for finding in command.findings:
            lines.append(f"  - {finding.severity}: {finding.message}")
    lines.append("")
    return "\n".join(lines)
