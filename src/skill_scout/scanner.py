"""Deterministically find similar, redacted user prompts across distinct chats."""

import hashlib
import re
from collections import Counter
from dataclasses import dataclass
from itertools import groupby

from .inputs import InputError as InputError
from .inputs import Turn, read_files
from .privacy import REDACTED

MAX_DISTINCT_PATTERNS = 1_000
MAX_FEATURES = 32
MAX_EXAMPLES = 3
MAX_EXAMPLE_CHARACTERS = 160
MIN_SIMILARITY_PERCENT = 55
MIN_CHATS = {"request": 3, "correction": 2}

WORDS = re.compile(r"[^\W\d_]{2,}", re.UNICODE)
CORRECTION = re.compile(
    r"^(?:please\s+)?(?:correction\b|actually\b|"
    r"do not\b|don['’]t\b|never\b|always\b|stop\b|instead\b|rather than\b|"
    r"from now on\b|next time\b|as (?:i|we) (?:said|asked)\b|"
    r"that(?:['’]s| is) (?:wrong|incorrect)\b)",
    re.I,
)
STOP = frozenset(
    """
    about after again all also am an and any are as at be because been before being both but by
    can could did do does done each either else for from get give had has have how i if in into is it
    its just let make may me might mine much my neither no not of on once one only or other our out
    over please put really said same shall should so some than that the their them then there these
    they this those through to too under until up us use used using very want was we were what when
    where which while who will with would you your
    actually always correction draft instead never prepare rather stop write
    create help need produce summary report redacted
    """.split()
)
GUARDS = (
    re.compile(r"\b(?:do not|don['’]t|never|without|avoid|skip|omit)\b", re.I),
    re.compile(r"\b(?:always|must|require)\b", re.I),
    re.compile(r"\b(?:exclude|remove|delete|drop|hide|disable)\b", re.I),
    re.compile(r"\b(?:include|keep|preserve|show|enable)\b", re.I),
    re.compile(r"\b(?:before|prior to|first)\b", re.I),
    re.compile(r"\b(?:after|afterwards|last)\b", re.I),
    re.compile(r"\b(?:only|unless|except)\b", re.I),
)
POLARITY_BOUNDARY = re.compile(
    rf"({GUARDS[0].pattern}|{GUARDS[1].pattern}|[.!?;]|\b(?:but|however|yet)\b)", re.I
)


@dataclass
class Pattern:
    words: frozenset[str]
    prohibited_words: frozenset[str]
    by_chat: dict[int, Turn]


def _features(text: str) -> frozenset[str]:
    words = []
    seen = set()
    for match in WORDS.finditer(text.replace(REDACTED, " ").casefold()):
        word = match.group()
        if word in STOP or word in seen:
            continue
        # A bounded feature set prevents long pasted context from dominating the scan cost.
        seen.add(word)
        words.append(word)
        if len(words) == MAX_FEATURES:
            break
    return frozenset(words)


def _similar(left: frozenset[str], right: frozenset[str]) -> bool:
    overlap = len(left & right)
    union = len(left) + len(right) - overlap
    return overlap >= 2 and overlap * 100 >= union * MIN_SIMILARITY_PERCENT


def _prohibited_features(text: str) -> frozenset[str]:
    # Keep the subject of a prohibition when an instruction also gives an
    # obligation. Identical vocabulary can otherwise mean opposite things.
    segments = POLARITY_BOUNDARY.split(text)
    prohibited = (
        clause
        for marker, clause in zip(segments[1::2], segments[2::2], strict=True)
        if GUARDS[0].fullmatch(marker)
    )
    return _features(" ".join(prohibited))


def _compatible(left: Pattern, right: Pattern) -> bool:
    shared = left.words & right.words
    return _similar(left.words, right.words) and (
        left.prohibited_words == right.prohibited_words
        or (
            (left.prohibited_words & shared) == (right.prohibited_words & shared)
            and _similar(left.prohibited_words, right.prohibited_words)
        )
    )


def _clusters(patterns: list[Pattern]) -> list[list[Pattern]]:
    groups: list[list[Pattern]] = []
    for pattern in patterns:
        for group in groups:
            if all(_compatible(pattern, member) for member in group):
                group.append(pattern)
                break
        else:
            groups.append([pattern])
    return groups


def _example(chat: int, turn: Turn) -> dict:
    text = turn.text
    if len(text) > MAX_EXAMPLE_CHARACTERS:
        text = text[: MAX_EXAMPLE_CHARACTERS - 1].rstrip() + "…"
    return {"chat": f"Chat {chat:02d}", "text": text, "date": turn.date}


def _finding(kind: str, guards: tuple[bool, ...], group: list[Pattern]) -> dict | None:
    by_chat = {}
    for pattern in group:
        for key, turn in pattern.by_chat.items():
            by_chat.setdefault(key, (pattern.words, turn))
    if len(by_chat) < MIN_CHATS[kind]:
        return None

    shared = Counter(word for words, _ in by_chat.values() for word in words)
    top_words = sorted(shared, key=lambda word: (-shared[word], word))
    keywords = [word for word in top_words if shared[word] >= 2][:8]
    if len(keywords) < 2:
        return None
    title_kind = "Recurring request" if kind == "request" else "Repeated correction"
    fingerprints = []
    for pattern in group:
        terms = ",".join(sorted(pattern.words))
        if pattern.prohibited_words:
            terms += "!" + ",".join(sorted(pattern.prohibited_words))
        fingerprints.append(terms)
    fingerprint = "|".join(fingerprints)
    identifier = hashlib.sha256(f"{kind}|{guards!s}|{fingerprint}".encode()).hexdigest()[:20]
    examples = [_example(index, by_chat[index][1]) for index in sorted(by_chat)[:MAX_EXAMPLES]]
    return {
        "id": identifier,
        "kind": kind,
        "title": f"{title_kind} · {', '.join(keywords[:5])}",
        "chat_count": len(by_chat),
        "keywords": keywords,
        "examples": examples,
    }


def scan_files(files: list[tuple[str, bytes]]) -> dict:
    """Return an offline scan report from explicit files without retaining raw input."""
    chats = read_files(files)
    patterns: dict[
        tuple[str, tuple[bool, ...], frozenset[str], frozenset[str]], dict[int, Turn]
    ] = {}
    for index, chat in enumerate(chats, 1):
        for turn in chat.prompts:
            features = _features(turn.text)
            if len(features) < 2:
                continue
            kind = "correction" if CORRECTION.match(turn.text) else "request"
            guards = tuple(bool(pattern.search(turn.text)) for pattern in GUARDS)
            prohibited = _prohibited_features(turn.text) if guards[0] and guards[1] else frozenset()
            signature = kind, guards, features, prohibited
            examples = patterns.setdefault(signature, {})
            examples.setdefault(index, turn)
            if len(patterns) > MAX_DISTINCT_PATTERNS:
                raise InputError(
                    "This scan exceeds 1,000 distinct patterns. Select fewer transcripts."
                )

    findings = []
    # Exact-pattern aggregation keeps repeated in-chat prompts from affecting chat counts or similarity.
    ordered = sorted(
        patterns, key=lambda item: (item[0], item[1], sorted(item[2]), sorted(item[3]))
    )
    for (kind, guards), matches in groupby(ordered, key=lambda item: item[:2]):
        candidates = [
            Pattern(signature[2], signature[3], patterns[signature]) for signature in matches
        ]
        for cluster in _clusters(candidates):
            finding = _finding(kind, guards, cluster)
            if finding is not None:
                findings.append(finding)

    findings.sort(key=lambda value: (-value["chat_count"], value["kind"], value["id"]))
    return {
        "chat_count": len(chats),
        "prompt_count": sum(len(chat.prompts) for chat in chats),
        "findings": findings,
    }
