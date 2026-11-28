# Transcript and skill formats

Skill Scout reads the transcript files you select. Save them as UTF-8 text. Each JSONL, NDJSON, Markdown or text file represents one conversation. A JSON bundle can hold several conversations.

The scanner looks at user messages for repetition across distinct conversations. Use a separate file or JSON chat record for each conversation. A request repeated four times in one conversation still counts as one chat. Keep role labels intact so replies, system instructions and tool output can be skipped.

## JSON Lines

Use `.jsonl` or `.ndjson` with one message object per line. Include a `role` and a plain-text `content` value. A timestamp is optional. ISO 8601 dates and times are easiest to interchange.

```jsonl
{"role":"user","content":"Create a weekly inventory digest with warehouse totals and reorder alerts.","timestamp":"2026-11-23T09:00:00Z"}
{"role":"assistant","content":"I will use the fictional warehouse inventory for the Monday digest."}
```

[JSONL sample](../examples/portable-chat.jsonl)

## JSON bundle

Use `.json` and place each conversation in the `chats` array. Each chat contains a `messages` array. Optional `id` and `date` fields help identify the conversation and date in the file. The importer also accepts a single chat object or an array of chat objects. A bare array of messages represents one conversation.

```json
{
  "chats": [
    {
      "id": "fictional-harbor-inventory",
      "date": "2026-11-24",
      "messages": [
        {
          "role": "user",
          "content": "Create a weekly inventory digest with warehouse totals and reorder alerts."
        },
        {
          "role": "assistant",
          "content": "This fictional digest covers the Harbor warehouse."
        }
      ]
    }
  ]
}
```

[Two-chat JSON bundle sample](../examples/portable-bundle.json)

## Markdown or text

Use `.md`, `.markdown` or `.txt`. Put `User:` and `Assistant:` at the start of a line. A role's text can start on the same line or on the following line. Use `System:` or `Tool:` for those sections. With no role labels, the whole file is treated as one user message. Label roles when saving a whole conversation that includes replies.

```text
User:
Create a weekly inventory digest with warehouse totals and reorder alerts.

Assistant:
This fictional digest covers the Pine warehouse.
```

[Labeled Markdown sample](../examples/labeled-chat.md)

These three samples describe the same inventory request in four different conversations. Select all three files in one scan to see the repeat, or run this command from the repository.

```sh
uv run --frozen --no-dev skill-scout scan examples/portable-chat.jsonl examples/portable-bundle.json examples/labeled-chat.md
```

## ChatGPT export

Extract your ChatGPT data export on your computer and select `conversations.json` or the relevant numbered conversation JSON file if your export has several. The supported layout stores messages in `mapping` and identifies the selected branch with `current_node`. Skill Scout imports text from that branch and skips attachments, images and alternative branches. Export layouts can change. If yours fails to import or exceeds the limits below, copy a few relevant conversations into the portable formats above. Keep the complete export private. [ChatGPT data export instructions](https://help.openai.com/en/articles/7260999-exporting-your-chatgpt-history-and-data)

## Input limits

| Limit | Per scan |
| --- | --- |
| Selected files | 32 |
| Bytes in one file | 1 MiB |
| Combined file bytes | 8 MiB |
| Conversations | 192 |
| Messages in one conversation | 1,000 |
| Messages across conversations | 8,000 |
| Characters in one text message | 32,768 |
| Branch nodes in one ChatGPT conversation | 2,000 |

## Exported skill drafts

Skill Scout exports the reviewed draft as one UTF-8 `SKILL.md` containing YAML frontmatter and Markdown instructions. Use up to 64 lowercase ASCII letters, digits and hyphens for `name`. Start and end with a letter or digit. Separate words with single hyphens. The editor accepts a one-line `description` of up to 1,024 characters and instructions up to 12,000 characters and 300 lines.

For an Agent Skills directory, put the file in a folder that matches its `name`.

```text
weekly-inventory-digest/
└── SKILL.md
```

Review the exported text, then add the skill using your host's instructions as a separate step. Project and personal folder locations and skill invocation vary. Check which Agent Skills locations your host and product surface support before moving the file. The draft is the portable part of this workflow. Transcript import is a separate Skill Scout feature. [Agent Skills specification](https://agentskills.io/specification) · [GitHub Copilot supported locations](https://docs.github.com/en/copilot/concepts/customizations/agent-skills)
