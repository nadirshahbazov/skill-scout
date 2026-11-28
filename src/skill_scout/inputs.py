"""Read only explicit in-memory inputs and retain redacted user messages."""

import hashlib
import json
import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import UTC, date, datetime

from .privacy import normalize, redact

MAX_FILES = 32
MAX_FILE_BYTES = 1_048_576
MAX_TOTAL_BYTES = 8_388_608
MAX_CHATS = 192
MAX_MESSAGES_PER_CHAT = 1_000
MAX_TOTAL_MESSAGES = 8_000
MAX_MESSAGE_CHARACTERS = 32_768
MAX_GRAPH_NODES = 2_000
EXTENSIONS = frozenset({".jsonl", ".ndjson", ".json", ".txt", ".md", ".markdown"})
ROLES = frozenset({"user", "assistant", "system", "developer", "tool", "function"})
TEXT_KINDS = frozenset({"text", "input_text", "output_text", "multimodal_text"})
HIDDEN_RECORD_FLAGS = ("is_visually_hidden_from_conversation", "is_user_system_message")
NON_MESSAGE_KINDS = frozenset({"metadata", "tool_call", "tool_use", "tool_result"})
ROLE_LINE = re.compile(
    r"^[ \t]*(?P<heading>#{1,6}[ \t]+)?(?:\*\*)?"
    r"(?P<role>user|assistant|system|developer|tool|function)(?:\*\*)?[ \t]*"
    r"(?:(?P<colon>:)(?:\*\*)?[ \t]*(?P<body>.*))?$",
    re.I,
)
FENCE = re.compile(r"^[ \t]{0,3}(?P<marker>`{3,}|~{3,})(?P<rest>.*)$")
USER_QUERY = re.compile(r"<user_query>(.*?)</user_query>", re.I | re.S)
BOILERPLATE = re.compile(r"^(?:notify the user|please notify the user)\b", re.I)


class InputError(ValueError):
    """The selected input could not be read safely."""


@dataclass(frozen=True, slots=True)
class Turn:
    text: str
    date: str | None


@dataclass(frozen=True, slots=True)
class Chat:
    prompts: tuple[Turn, ...]
    fingerprint: str
    identity: str | None
    message_count: int


def _json(text: str):
    # Decode failures can embed the original input. Suppress the exception chain.
    try:
        return json.loads(text)
    except (ValueError, RecursionError):
        raise InputError("Expected valid JSON in the selected transcript.") from None


def _objects(items, error: str) -> list[dict]:
    if not isinstance(items, list) or any(not isinstance(item, dict) for item in items):
        raise InputError(error)
    return items


def _iso_timestamp(value) -> str | None:
    try:
        if type(value) in {int, float}:
            return datetime.fromtimestamp(value, UTC).isoformat()
        if isinstance(value, str) and len(value) <= 64:
            if len(value) == 10:
                return date.fromisoformat(value).isoformat()
            moment = datetime.fromisoformat(value)
            return moment.astimezone(UTC).isoformat() if moment.tzinfo else moment.isoformat()
    except (ValueError, OverflowError, OSError):
        pass
    return None


def _timestamp(message: dict) -> str | None:
    for key in ("timestamp", "date", "created_at", "create_time"):
        if (timestamp := _iso_timestamp(message.get(key))) is not None:
            return timestamp
    return None


def _identity(chat: dict, namespace: str) -> str | None:
    value = chat.get("id", chat.get("conversation_id"))
    if (isinstance(value, str) and 1 <= len(value) <= 256) or (
        type(value) is int and -(2**63) <= value < 2**63
    ):
        return hashlib.sha256(f"{namespace}\0{value}".encode("utf-8", errors="replace")).hexdigest()
    return None


def _text(value, depth: int = 0) -> str:
    if depth > 8:
        raise InputError("Message content is nested too deeply. Export plain text parts.")
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return "\n".join(_text(part, depth + 1) for part in value)
    if isinstance(value, dict):
        kind = value.get("type", value.get("content_type"))
        if kind is not None and (not isinstance(kind, str) or kind not in TEXT_KINDS):
            return ""
        for key in ("text", "parts", "content"):
            if key in value:
                return _text(value[key], depth + 1)
        return ""
    raise InputError("Message content must use text or structured text parts.")


def _unwrapped(record: dict) -> tuple[dict, str | None]:
    message = record.get("message", record)
    if not isinstance(message, dict):
        raise InputError("Each message wrapper must contain a JSON object.")
    author = message.get("author")
    role = record.get("role", message.get("role"))
    if role is None and isinstance(author, dict):
        role = author.get("role")
    if role is None:
        kind = record.get("type")
        if isinstance(kind, str) and kind in NON_MESSAGE_KINDS:
            return message, None
        raise InputError("Each message must include a role such as user or assistant.")
    if not isinstance(role, str):
        raise InputError("A message role must be text.")
    for nested_role in (
        message.get("role"),
        author.get("role") if isinstance(author, dict) else None,
    ):
        if isinstance(nested_role, str) and nested_role.casefold() != role.casefold():
            raise InputError("The outer and nested message roles must agree.")
    normalized = role.casefold()
    return message, normalized if normalized in ROLES else None


def _user_text(content: str) -> str:
    tags = USER_QUERY.findall(content)
    if tags:
        content = "\n".join(tags)
    content = content.strip()
    return "" if BOILERPLATE.match(content) else content


def _chat(messages: list[dict], metadata: dict, *, namespace: str = "portable") -> Chat:
    if len(messages) > MAX_MESSAGES_PER_CHAT:
        raise InputError("A selected conversation exceeds 1,000 messages.")
    created = _timestamp(metadata)
    digest = hashlib.sha256()
    prompts = []
    for record in messages:
        message, role = _unwrapped(record)
        if role not in {"user", "assistant"}:
            continue
        message_metadata = message.get("metadata")
        if isinstance(message_metadata, dict) and any(
            message_metadata.get(flag) is True for flag in HIDDEN_RECORD_FLAGS
        ):
            continue
        content = _text(
            message.get("content", message.get("text", record.get("content", record.get("text"))))
        )
        if len(content) > MAX_MESSAGE_CHARACTERS:
            raise InputError("A text message exceeds 32,768 characters. Export a shorter excerpt.")
        if role == "user":
            content = _user_text(content)
        canonical_text = " ".join(normalize(content).split())
        if not canonical_text:
            continue
        timestamp = _timestamp(record) or _timestamp(message) or created
        digest.update(json.dumps((role, canonical_text, timestamp), ensure_ascii=True).encode())
        digest.update(b"\n")
        if role == "user":
            safe = redact(content)
            if safe:
                prompts.append(Turn(safe, timestamp[:10] if timestamp else None))
    return Chat(tuple(prompts), digest.hexdigest(), _identity(metadata, namespace), len(messages))


def _active_branch(data: dict) -> list[dict]:
    mapping = data.get("mapping")
    pointer = data.get("current_node")
    if not isinstance(mapping, dict) or not isinstance(pointer, str) or pointer not in mapping:
        raise InputError("A ChatGPT conversation needs a mapping and a valid current_node.")
    if len(mapping) > MAX_GRAPH_NODES:
        raise InputError("A ChatGPT conversation exceeds 2,000 branch nodes.")
    visited: set[str] = set()
    messages = []
    while pointer is not None:
        if not isinstance(pointer, str) or pointer in visited:
            raise InputError(
                "The selected ChatGPT conversation branch contains an invalid parent or cycle."
            )
        visited.add(pointer)
        node = mapping.get(pointer)
        if not isinstance(node, dict):
            raise InputError("The selected ChatGPT conversation branch refers to a missing node.")
        message = node.get("message")
        if message is not None:
            if not isinstance(message, dict):
                raise InputError(
                    "A ChatGPT conversation node must contain a message object or null."
                )
            messages.append(message)
        pointer = node.get("parent")
    return list(reversed(messages))


def _portable(item: dict) -> Chat:
    if "mapping" in item or "current_node" in item:
        return _chat(_active_branch(item), item, namespace="chatgpt")
    return _chat(_objects(item.get("messages"), "Each portable chat needs a messages array."), item)


def _json_chats(text: str) -> Iterator[Chat]:
    root = _json(text)
    if isinstance(root, dict) and "chats" in root:
        for item in _objects(root["chats"], "A portable JSON bundle needs a chats array."):
            yield _portable(item)
    elif isinstance(root, dict):
        yield _portable(root)
    elif isinstance(root, list):
        items = _objects(root, "A JSON transcript array must contain objects.")
        if items and any(key in items[0] for key in ("messages", "mapping", "current_node")):
            for item in items:
                yield _portable(item)
        else:
            yield _chat(items, {})
    else:
        raise InputError("Use a JSON chat object, messages array or portable chats bundle.")


def _json_lines(text: str) -> list[dict]:
    output = []
    # Keep LF and CR record endings. Other Unicode line separators may be
    # literal characters inside a JSON string.
    for line_no, line in enumerate(re.split(r"\r\n?|\n", text), 1):
        if not line.strip():
            continue
        if len(output) == MAX_MESSAGES_PER_CHAT:
            raise InputError("A selected conversation exceeds 1,000 messages.")
        try:
            record = _json(line)
        except InputError:
            raise InputError(f"Invalid JSON on line {line_no} of a selected transcript.") from None
        if not isinstance(record, dict):
            raise InputError(
                f"Expected a message object on line {line_no} of a selected transcript."
            )
        output.append(record)
    return output


def _text_turns(text: str) -> list[dict]:
    messages = []
    body: list[str] = []
    role = None
    active_fence = None
    for line in text.splitlines():
        fence = FENCE.match(line)
        if active_fence:
            if fence and fence["marker"].startswith(active_fence) and not fence["rest"].strip():
                active_fence = None
        elif fence:
            active_fence = fence["marker"]
        else:
            marker = ROLE_LINE.match(line)
            if marker and (marker["heading"] or marker["colon"]):
                if role is not None:
                    messages.append({"role": role, "content": "\n".join(body)})
                if len(messages) >= MAX_MESSAGES_PER_CHAT:
                    raise InputError("A selected conversation exceeds 1,000 messages.")
                role, body = marker["role"], [marker["body"] or ""]
                continue
        if role is not None:
            body.append(line)
    if role is None:
        return [{"role": "user", "content": text}]
    messages.append({"role": role, "content": "\n".join(body)})
    return messages


def _decode(raw: bytes) -> str:
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise InputError("Save the selected transcripts as UTF-8 text.") from None
    if "\0" in text:
        raise InputError("Binary inputs are unsupported. Select a text transcript.")
    return text


def _read(extension: str, raw: bytes) -> Iterable[Chat]:
    text = _decode(raw)
    if extension == ".json":
        return _json_chats(text)
    messages = _json_lines(text) if extension in {".jsonl", ".ndjson"} else _text_turns(text)
    return (_chat(messages, {}),)


def _extension(name: str) -> str:
    _, dot, suffix = name.rpartition(".")
    extension = dot + suffix.casefold()
    if extension not in EXTENSIONS:
        raise InputError("Choose .jsonl, .ndjson, .json, .txt, .md or .markdown transcript files.")
    return extension


def read_files(files: list[tuple[str, bytes]]) -> list[Chat]:
    if len(files) > MAX_FILES:
        raise InputError("Select at most 32 transcript files per scan.")
    if any(len(raw) > MAX_FILE_BYTES for _, raw in files):
        raise InputError("Each selected transcript must be at most 1 MiB.")
    if sum(len(raw) for _, raw in files) > MAX_TOTAL_BYTES:
        raise InputError("Selected transcripts must stay within 8 MiB total.")

    count = 0
    total_messages = 0
    unique: list[Chat] = []
    seen_files = set()
    for name, raw in files:
        extension = _extension(name)
        signature = extension, hashlib.sha256(raw).digest()
        if signature in seen_files:
            continue
        seen_files.add(signature)
        for chat in _read(extension, raw):
            count += 1
            total_messages += chat.message_count
            if count > MAX_CHATS or total_messages > MAX_TOTAL_MESSAGES:
                raise InputError("Select at most 192 conversations and 8,000 messages per scan.")
            if chat.prompts:
                unique.append(chat)
    # Prefer a fuller representation when the same explicit chat ID appears in multiple exports.
    ordered = sorted(
        unique,
        key=lambda chat: (
            chat.identity is None,
            -chat.message_count,
            chat.fingerprint,
            chat.identity or "",
        ),
    )
    seen_conversations = set()
    seen_content = set()
    result = []
    for chat in ordered:
        if chat.identity and chat.identity in seen_conversations:
            continue
        if chat.identity is None and chat.fingerprint in seen_content:
            continue
        if chat.identity:
            seen_conversations.add(chat.identity)
        seen_content.add(chat.fingerprint)
        result.append(chat)
    return sorted(result, key=lambda chat: (chat.fingerprint, chat.identity or ""))
