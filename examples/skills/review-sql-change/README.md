# Review a SQL change

Review a SQL change against its intended behavior. Connect each finding
to the affected line, its possible effect, and a focused verification.

[Download raw SKILL.md](https://raw.githubusercontent.com/nadirshahbazov/skill-scout/refs/heads/main/examples/skills/review-sql-change/SKILL.md) · [Read the skill](SKILL.md)

## The fictional chats

Each row is the user message in a separate conversation. [Read the transcript bundle](transcripts.json)

| Chat | User message |
| --- | --- |
| 1 | Review this SQL change. Show the line and expected effect for each finding, and suggest one static check for the customer summary query. |
| 2 | Review this SQL change. Show the line and expected effect for each finding, and suggest one static check for the monthly totals query. |
| 3 | Review this SQL change. Show the line and expected effect for each finding, and suggest one static check for the invoice report query. |
| 4 | Plan a board game evening with snacks and a shared playlist. |

## Run the offline scan

From the repository, run this command after installing Skill Scout.

```sh
uv run --frozen --no-dev skill-scout scan examples/skills/review-sql-change/transcripts.json
```

The first two lines of output identify the finding. The command also prints
the three matching excerpts.

```text
4 distinct chats · 4 user prompts
- Recurring request · change, check, effect, expected, finding (3 chats)
```

## How the skill was made

The matching requests ask for the same review format across different
queries. The reviewed skill adds the inputs the reviewer needs, including
dialect, intended result and any supplied schema. It asks the reviewer to
cite the affected line, distinguish confirmed findings from uncertainty,
and suggest a synthetic check. It reviews the SQL statically. For a separate
deterministic review tool, see the [SQL Code Review Agent](https://github.com/nadirshahbazov/sql-code-review-agent).

## Try it with a new SQL change

```text
Use the review-sql-change skill to review this PostgreSQL change.

Intended result: Return orders that have no dispatch date.
Schema: orders(order_id integer, dispatched_at timestamp NULL)

  SELECT order_id FROM orders
- WHERE dispatched_at IS NULL;
+ WHERE dispatched_at = NULL;
```
