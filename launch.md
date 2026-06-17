# Launch Plan: readme-command-check

## Suggested GitHub Repository Name

readme-command-check

## GitHub Description

Check README shell commands before users copy broken quickstarts.

## GitHub Topics

- readme
- documentation
- cli
- developer-tools
- devex
- ci
- testing
- open-source
- python
- quality-assurance

## README Hero Tagline

Check README shell commands before users copy broken quickstarts.

## X/Twitter Launch Post

I built `readme-command-check`: a tiny Python CLI that extracts shell commands from README fences, flags risky or placeholder commands, and can enforce that quickstarts contain real commands.

Useful before launching a repo or accepting README changes.

https://github.com/itscloud0/readme-command-check

## LinkedIn Launch Post

I published `readme-command-check`, a small open-source CLI for maintainers who want README quickstarts to be less fragile.

It parses shell code fences, reports commands by section, flags risky copy-paste snippets, and can fail CI when a required quickstart section has no commands.

The default mode is static and safe. Explicit `--run` support is available for trusted repositories.

https://github.com/itscloud0/readme-command-check

## Hacker News Title

Show HN: readme-command-check - check README shell commands before launch

## Reddit Post

Subreddit: r/opensource

Title: I built a small CLI to check README shell commands before users copy them

Post:

I made `readme-command-check`, a zero-dependency Python CLI that extracts shell commands from README Markdown fences, flags risky or placeholder snippets, and can require that quickstart sections include commands.

It is meant for small OSS repos where the first install command matters, but a full docs testing setup is more than you need.

Repo: https://github.com/itscloud0/readme-command-check

## Demo Captions

1. Scan a README and summarize every shell command fence.
2. Require a quickstart section with real commands.
3. Catch remote shell pipes before they become copy-paste install docs.
4. Emit JSON for CI or coding-agent context.
5. Run trusted commands only when `--run` is explicit.

## Good First Issues

1. Add support for more terminal prompt prefixes
   - Include common prompts from fish, PowerShell, and copied CI logs.
2. Add a `--quiet` output mode
   - Print only status and blocker summaries for CI logs.
3. Improve line numbers for multi-line commands
   - Preserve the start and end line for commands joined with backslashes.

## Roadmap Issues

1. Add GitHub Actions annotation output
   - Emit workflow commands so README command findings appear inline in CI.
2. Add SARIF output
   - Let teams upload README command findings to code scanning.
3. Add project config support
   - Allow maintainers to permit known commands and tune severity levels.

## Suggested First Release Title

readme-command-check v0.1.0

## Short First Release Notes

Initial release with README shell fence parsing, required-section checks, static command blockers, optional trusted execution, markdown output, JSON output, tests, and CI.

## What Not To Claim

- Do not claim full Markdown compliance.
- Do not claim sandboxed command execution.
- Do not claim it replaces integration tests.
- Do not claim it proves every README command works.

## Known Limitations

- Static command checks are heuristic.
- Only shell-like fenced code blocks are inspected.
- Command execution is opt-in and not sandboxed.
- v0.1 does not support config files or inline annotations.

## Maintainer Note

Keep the project focused on README command trust. The best next improvements make CI output clearer and reduce false positives without turning the tool into a broad documentation framework.
