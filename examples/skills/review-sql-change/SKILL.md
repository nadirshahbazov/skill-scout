---
name: "review-sql-change"
description: "Review a SQL change for documented behavior and likely correctness issues using the supplied dialect and evidence."
---

# Review a SQL change

1. Confirm the SQL dialect, intended result and which query lines were changed.
2. Review the changed SQL for null comparisons, join behavior, filters and grouping. Use supplied schema and constraints when making a claim.
3. For each finding, quote the relevant line, explain the possible effect, and propose one focused verification with a synthetic example.
4. Mark the finding as confirmed or uncertain and list any missing context. Review the query statically and leave execution to the user.
5. Summarize the most important issue first. State explicitly when the supplied slice cannot establish the full query behavior.

[Fictional chats and how this skill was made](https://github.com/nadirshahbazov/skill-scout/tree/main/examples/skills/review-sql-change)
