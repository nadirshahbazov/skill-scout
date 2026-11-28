"""Limits and privacy checks at the scanner boundary."""

import json

import pytest

from skill_scout.scanner import InputError, scan_files


@pytest.mark.parametrize(
    ("name", "raw"),
    [
        ("malformed.json", b'{"chats":[{"messages":[{"role":"user","content":{"text":123}}]}]}'),
        ("broken.jsonl", b'{"role":"user", "content":"private-fixture-value"\n'),
        ("bad-chat.json", b'{"chats":[{"messages": "private-fixture-value"}]}'),
        ("bad-encoding.txt", b"private-fixture-value \xff\xff"),
        ("example.zip", b"PK\x03\x04private-fixture-value"),
        ("deep.json", b"[" * 1200 + b'"private-fixture-value"' + b"]" * 1200),
    ],
)
def test_invalid_input_returns_a_safe_actionable_error(name, raw):
    with pytest.raises(InputError) as failure:
        scan_files([(name, raw)])
    assert str(failure.value).strip()
    assert "private-fixture-value" not in str(failure.value)
    assert len(str(failure.value)) <= 400


def test_chatgpt_mapping_cycles_fail_safely():
    source = {
        "current_node": "cycle",
        "mapping": {
            "cycle": {
                "parent": "cycle",
                "message": {
                    "author": {"role": "user"},
                    "content": {"parts": ["secret-cycle-value"]},
                },
            }
        },
    }
    with pytest.raises(InputError) as failure:
        scan_files([("conversation.json", json.dumps([source]).encode())])
    assert "secret-cycle-value" not in str(failure.value)


def test_redaction_covers_examples_keywords_and_source_labels():
    values = [
        "fixture-pass-6701",
        "avery@demo.example",
        r"C:\Users\Avery\vault\memo.txt",
        "/home/avery/private/memo.txt",
        "9876543210acbdefedcba123456789aa",
    ]
    hints = [
        f"password={values[0]} {values[1]}",
        f"{values[2]} {values[3]}",
        values[4],
    ]
    request = "Build a weekly inventory digest with warehouse totals and reorder alerts."
    files = [
        (
            f"private-source-{index}-avery@demo.example.json",
            json.dumps(
                {
                    "id": "private-chat-" + str(index),
                    "title": "Private export title",
                    "messages": [{"role": "user", "content": f"{request} {hint}"}],
                }
            ).encode(),
        )
        for index, hint in enumerate(hints)
    ]
    report = scan_files(files)
    (finding,) = report["findings"]
    assert finding["chat_count"] == 3
    assert len(finding["examples"]) == 3
    serialized = json.dumps(report).casefold()
    for value in [*values, "private-source", "private-chat", "private export title"]:
        assert value.casefold().replace("\\", "\\\\") not in serialized
    assert all("[REDACTED]" in row["text"] for row in finding["examples"])
    assert all(len(row["text"]) <= 160 for row in finding["examples"])


def test_files_above_the_count_and_size_limits_are_rejected():
    too_many = [(f"transcript-{index}.txt", b"One short message.") for index in range(33)]
    one_oversized = [("large.txt", b"x" * (1_048_576 + 1))]
    each_at_limit = b"x" * 1_048_576
    above_total = [(f"total-{index}.txt", each_at_limit) for index in range(9)]

    for source in (too_many, one_oversized, above_total):
        with pytest.raises(InputError) as failure:
            scan_files(source)
        assert str(failure.value).strip()


def test_excess_chat_and_message_counts_are_rejected():
    message = {"role": "user", "content": "A synthetic prompt."}
    over_chats = {"chats": [{"id": str(index), "messages": [message]} for index in range(193)]}
    over_messages = {"messages": [message] * 1001}

    over_total = {"chats": [{"id": str(index), "messages": [message] * 1000} for index in range(9)]}

    for source in (over_chats, over_messages, over_total):
        with pytest.raises(InputError):
            scan_files([("bounded.json", json.dumps(source).encode())])


def test_anonymous_and_identified_formats_deduplicate_same_dialogue():
    dialog = [
        {"role": "user", "content": "Build a weekly inventory digest with warehouse totals."},
        {"role": "assistant", "content": "I can prepare a draft."},
    ]
    flat = b"\n".join(json.dumps(message).encode() for message in dialog)
    wrapped = json.dumps({"id": "same-dialogue", "messages": dialog}).encode()
    report = scan_files([("flat.jsonl", flat), ("portable.json", wrapped)])
    assert report["chat_count"] == report["prompt_count"] == 1
