# Review a SQL change

Three fictional chats ask for a SQL review with line-linked findings and
one verification idea. A separate board-game request stays outside the match.

[Review or save SKILL.md](SKILL.md) · [Read the synthetic transcript bundle](transcripts.json)

Run the example from the repository after installing Skill Scout.

```sh
uv run --frozen --no-dev skill-scout scan examples/skills/review-sql-change/transcripts.json
```

The reviewed draft focuses on dialect, evidence and missing context so it can
be reused across reports. For a separate tool that applies deterministic SQL
review rules, see the [SQL Code Review Agent](https://github.com/nadirshahbazov/sql-code-review-agent).
