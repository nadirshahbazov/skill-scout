# Turn requirements into acceptance criteria

Write testable criteria tied to the original statements. Keep missing
conditions and thresholds visible so someone can answer them before testing.

[Download raw SKILL.md](https://raw.githubusercontent.com/nadirshahbazov/skill-scout/refs/heads/main/examples/skills/draft-acceptance-criteria/SKILL.md) · [Read the skill](SKILL.md)

## The fictional chats

Each row is the user message in a separate conversation. [Read the transcript bundle](transcripts.json)

| Chat | User message |
| --- | --- |
| 1 | Turn these approval requirements into testable acceptance criteria. Cite the source for each criterion and flag any missing threshold for the invoice workflow. |
| 2 | Turn these approval requirements into testable acceptance criteria. Cite the source for each criterion and flag any missing threshold for the purchase workflow. |
| 3 | Turn these approval requirements into testable acceptance criteria. Cite the source for each criterion and flag any missing threshold for the finance workflow. |
| 4 | Plan a board game evening with snacks and a shared playlist. |

## Run the offline scan

From the repository, run this command after installing Skill Scout.

```sh
uv run --frozen --no-dev skill-scout scan examples/skills/draft-acceptance-criteria/transcripts.json
```

The first two lines of output identify the finding. The command also prints
the three matching excerpts.

```text
4 distinct chats · 4 user prompts
- Recurring request · acceptance, approval, cite, criteria, criterion (3 chats)
```

## How the skill was made

The match links three workflows with the same need for testable, traceable
criteria. The reviewed skill gives each behavior an observable outcome,
cites the source requirement, preserves units and exceptions, and turns
missing decisions into questions. For a separate tool that also tracks
task plans and revisions, see the [Requirements-to-Tasks Agent](https://github.com/nadirshahbazov/requirements-to-tasks-agent).

## Try it with a new requirement set

```text
Use the draft-acceptance-criteria skill with these requirements.

REQ-01: Customers can cancel their own orders while the order is in Draft status.
REQ-02: Each cancellation records the order ID, timestamp, and supplied reason.
REQ-03: The system rejects cancellations made after the cancellation window.
The source does not specify the length of the cancellation window.
```
