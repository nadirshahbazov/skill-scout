"""Validate, propose and render portable Agent Skills drafts."""

import json
import re
import unicodedata

from pydantic import BaseModel, ConfigDict, Field, field_validator


class SkillDraft(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)

    name: str = Field(min_length=1, max_length=64, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    description: str = Field(min_length=1, max_length=1_024)
    instructions: str = Field(min_length=1, max_length=12_000)

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: str) -> str:
        if (
            not value.strip()
            or value.splitlines() != [value]
            or any(unicodedata.category(char) in {"Cc", "Cs"} for char in value)
        ):
            raise ValueError("Enter one line of text for the description.")
        return value

    @field_validator("instructions")
    @classmethod
    def validate_instructions(cls, value: str) -> str:
        value = value.replace("\r\n", "\n").replace("\r", "\n")
        if (
            not value.strip()
            or len(value.splitlines()) > 300
            or any(
                unicodedata.category(char) in {"Cc", "Cs"} and char not in "\n\t" for char in value
            )
        ):
            raise ValueError("Enter at most 300 lines of plain Markdown text.")
        return value


def draft_for_finding(finding: dict) -> SkillDraft:
    """Propose an editable outline without promoting quoted transcript text to instructions."""
    title = " ".join(finding["title"].split())[:140] or "Recurring task"
    title = "".join(char for char in title if unicodedata.category(char) not in {"Cc", "Cs"})
    kind = finding["kind"]
    name = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:64].rstrip("-")
    if kind == "correction":
        description = f"Use when a task involves this recurring correction: {title}"
        steps = [
            "Identify where the correction applies to the current work.",
            "Confirm the intended behavior and any exceptions with the user.",
            "Check the result against that confirmed preference before sharing it.",
        ]
    else:
        description = f"Use when the user requests this recurring task: {title}"
        steps = [
            "Confirm the required input, audience, and output format.",
            "Complete the work using the constraints supplied for the current task.",
            "Review the result against the request and identify any unresolved details.",
        ]
    topics = ", ".join(
        keyword for keyword in finding["keywords"][:8] if re.fullmatch(r"[\w-]{1,60}", keyword)
    )
    instructions = [
        f"# {name or kind}",
        "",
        "## Procedure",
        "",
        *(f"{index}. {step}" for index, step in enumerate(steps, 1)),
        "",
        "## Review before use",
        "",
        f"This draft is based on a pattern from {finding['chat_count']} chats.",
        "Replace the outline with a concrete procedure and examples that you want to reuse.",
    ]
    if topics:
        instructions.append(f"Topics to consider: {topics}.")
    return SkillDraft(
        name=name or f"{kind}-routine",
        description=description,
        instructions="\n".join(instructions),
    )


def render_skill(draft: SkillDraft) -> str:
    """Render safe scalar frontmatter followed by the reviewed Markdown body."""
    name = json.dumps(draft.name)
    description = json.dumps(draft.description, ensure_ascii=False)
    body = draft.instructions
    if not body.endswith("\n"):
        body += "\n"
    return f"---\nname: {name}\ndescription: {description}\n---\n\n{body}"
