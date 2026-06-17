# readme-command-check v0.1.0

First public release.

`readme-command-check` is a small CLI that extracts shell commands from README code fences, checks for broken quickstart patterns, and optionally runs trusted commands.

Highlights:

- Parse `bash`, `sh`, `zsh`, `console`, and `terminal` fences.
- Require commands under sections such as quickstart or installation.
- Flag placeholder, privileged, destructive, remote-shell, package-publish, and force-push commands.
- Emit markdown or JSON reports for local use and CI.
- Run non-blocked commands only when explicitly requested with `--run`.
