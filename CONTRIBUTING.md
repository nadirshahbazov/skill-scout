# Contributing to Skill Scout

Use Python 3.12 and the locked dependencies.

```sh
uv sync --frozen --group dev
uv run --frozen playwright install chromium
uv run --frozen ruff check .
uv run --frozen ruff format --check .
uv run --frozen pytest
```

For an importer or pattern issue, include the Skill Scout version, your
operating system and a small fictional transcript that reproduces it.
Use synthetic data in tests, screenshots and public issues. Describe the
expected conversation count, missing match, or false match so another
person can confirm the fix.

Changes to transcript handling should keep source files read-only, use
bounded parsing, and cover the intended behavior and a nearby case that
should stay separate. Run the browser tests when changing the review flow.
