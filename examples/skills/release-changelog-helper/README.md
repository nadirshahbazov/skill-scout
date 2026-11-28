# Write release notes from a change list

Turn approved changes into public release notes that explain what users gain,
what they need to do, and which changes still need confirmation.

[Download raw SKILL.md](https://raw.githubusercontent.com/nadirshahbazov/skill-scout/refs/heads/main/examples/skills/release-changelog-helper/SKILL.md) · [Read the skill](SKILL.md)

## The fictional chats

These are the user messages from the four bundled conversations.

| Chat | User message |
| --- | --- |
| A | Draft public changelog notes for the fictional Orchard Clock release. Summarize restored calendar reminders and clearer import errors in plain language. |
| B | Write public changelog notes for the fictional Orchard Clock release. Cover the restored calendar reminders and improved import errors in plain language. |
| C | Prepare public changelog notes for the fictional Orchard Clock release. Explain restored calendar reminders and clearer import errors in plain language. |
| D | Sketch a floor plan for a weekend board-game cafe with a quiet table beside the window. |

The JSONL sources also include the fictional replies. [Chat A](../../../src/skill_scout/demo_data/chat-a.jsonl) · [Chat B](../../../src/skill_scout/demo_data/chat-b.jsonl) · [Chat C](../../../src/skill_scout/demo_data/chat-c.jsonl) · [Chat D](../../../src/skill_scout/demo_data/chat-d.jsonl)

## Run the offline scan

From the repository, run this command after installing Skill Scout.

```sh
uv run --frozen --no-dev skill-scout demo
```

The first two lines of output identify the finding. The command also prints
the three matching excerpts.

```text
4 distinct chats · 4 user prompts
- Recurring request · calendar, changelog, clock, errors, fictional (3 chats)
```

![Skill Scout showing the changelog suggestion and its three fictional excerpts](../../../docs/screenshots/suggestion-queue.png)

## How the skill was made

The match points to a request for plain-language changelog notes. The
reviewed skill turns that request into steps that work across products.
It takes an approved change list and the release audience, groups changes
by user impact, and flags uncertain shipping or migration details for review.
You can walk through drafting and exporting in the browser. [Illustrated review and export](../../../docs/GETTING_STARTED.md#4-review-and-export-a-draft)

## Try it with a new change list

```text
Use the release-changelog-helper skill to write public release notes.

Product and version: Atlas Board 2.4.0
Audience: Workspace administrators
Approved changes:
- Search can include archived boards.
- A duplicate CSV import now identifies the affected row.
Migration: Enable Archived boards under Search settings to include those boards.
Pending confirmation: The new avatar editor may ship in a later release.
```
