# Contributing

Thanks for improving `readme-command-check`.

## Local Setup

```bash
python3 -m venv .venv
.venv/bin/python -m pip install .
.venv/bin/python -m unittest discover -s tests
```

## Guidelines

- Keep the default behavior safe and static.
- Add fixtures for every parser edge case.
- Prefer clear failure messages over broad policy expansion.
- Avoid adding dependencies unless the parser cannot stay reliable without one.

## Useful Changes

- More shell prompt formats.
- More command safety checks with focused tests.
- Better CI output formats for annotations.
