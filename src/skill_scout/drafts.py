"""Validate, propose and render portable Agent Skills drafts."""

import json
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .scanner import MAX_EXAMPLE_CHARACTERS, MAX_EXAMPLES


@dataclass(frozen=True)
class Outline:
    name: str
    title: str
    description: str
    steps: tuple[str, ...]


CHANGELOG = Outline(
    name="draft-release-notes",
    title="Draft release notes",
    description="Draft a changelog from supplied changes and describe their user impact.",
    steps=(
        "Review the supplied change list and confirm the audience and release scope.",
        "Group related changes and explain what each change means for users.",
        "Include migration or upgrade steps when the source documents them.",
        "Check dates, versions and claims against the source, and flag missing details.",
    ),
)
SQL_REVIEW = Outline(
    name="review-sql-change",
    title="Review a SQL change",
    description="Review a supplied SQL query or diff and explain findings with source evidence.",
    steps=(
        "Confirm the SQL dialect, intended result and supplied query or diff scope.",
        "Inspect the SQL as text for null handling, join behavior, filters and aggregation.",
        "Point to the affected expression and explain its effect, including missing context.",
        "Suggest a focused verification for each finding and keep proposed changes separate.",
    ),
)
ACCEPTANCE = Outline(
    name="draft-acceptance-criteria",
    title="Draft acceptance criteria",
    description="Turn supplied requirements into observable, source-linked acceptance criteria.",
    steps=(
        "Identify the behaviors and outcomes described in the supplied requirements.",
        "Write a verifiable criterion for each behavior and link it to its source requirement.",
        "Record any missing threshold or business rule as a question for the owner.",
        "Check that each expected outcome is observable and supported by the source.",
    ),
)
CORRECTION = Outline(
    name="apply-confirmed-correction",
    title="Apply a confirmed correction",
    description="Check related work against a recurring correction after confirming its scope.",
    steps=(
        "Confirm the intended behavior and where it applies to the current task.",
        "Clarify any exceptions that affect the result.",
        "Add the confirmed preference to the review checklist and check the result against it.",
    ),
)
RECURRING_TASK = Outline(
    name="repeat-a-task",
    title="Carry out a recurring task",
    description="Carry out a recurring task using confirmed inputs and output requirements.",
    steps=(
        "Identify the intended result, audience and available inputs.",
        "Confirm any missing constraints that would change the result.",
        "Complete the work and check it against the agreed requirements before delivery.",
    ),
)
REQUEST_OUTLINES = (
    (CHANGELOG, ({"changelog"}, {"release", "notes"})),
    (SQL_REVIEW, ({"sql", "review"}, {"sql", "diff", "check"})),
    (ACCEPTANCE, ({"acceptance", "criteria"},)),
)
RECOGNIZED_WORDS = frozenset(
    word for _, alternatives in REQUEST_OUTLINES for terms in alternatives for word in terms
)
WORDS = re.compile(r"[^\W\d_]+", re.UNICODE)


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
    """Build an editable procedure from a bounded vocabulary shared by the finding's chats."""
    outline = _select_outline(finding)
    instructions = [
        f"# {outline.title}",
        "",
        "## Procedure",
        "",
        *(f"{index}. {step}" for index, step in enumerate(outline.steps, 1)),
        "",
        "## Review before use",
        "",
        "Review this outline and add only the confirmed details you want to reuse.",
    ]
    return SkillDraft(
        name=outline.name,
        description=outline.description,
        instructions="\n".join(instructions),
    )


def _select_outline(finding: dict) -> Outline:
    if finding["kind"] == "correction":
        return CORRECTION

    # The visible keyword list may omit a repeated term such as SQL. Count just
    # allowlisted words in the bounded excerpts and never copy excerpt text.
    repeated = Counter()
    for example in finding.get("examples", ())[:MAX_EXAMPLES]:
        excerpt = example["text"][:MAX_EXAMPLE_CHARACTERS].casefold()
        repeated.update(RECOGNIZED_WORDS.intersection(WORDS.findall(excerpt)))
    words = RECOGNIZED_WORDS.intersection(finding["keywords"])
    words = words.union(word for word, count in repeated.items() if count >= 2)
    matches = [
        outline
        for outline, alternatives in REQUEST_OUTLINES
        if any(terms <= words for terms in alternatives)
    ]
    return matches[0] if len(matches) == 1 else RECURRING_TASK


def render_skill(draft: SkillDraft) -> str:
    """Render safe scalar frontmatter followed by the reviewed Markdown body."""
    name = json.dumps(draft.name)
    description = json.dumps(draft.description, ensure_ascii=False)
    body = draft.instructions
    if not body.endswith("\n"):
        body += "\n"
    return f"---\nname: {name}\ndescription: {description}\n---\n\n{body}"
