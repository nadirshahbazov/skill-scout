"""Scanner acceptance cases using only synthetic conversations."""

import json

from skill_scout.scanner import scan_files

REQUEST = "Create a weekly inventory digest with warehouse totals and reorder alerts."
CORRECTION = "Never send the audit digest without listing the missing suppliers."


def encoded(value):
    return json.dumps(value, ensure_ascii=False).encode()


def messages(prompt, reply):
    return [{"role": "user", "content": prompt}, {"role": "assistant", "content": reply}]


def bundle(*dialogs):
    return (
        "chats.json",
        encoded({"chats": [{"messages": messages(prompt, reply)} for prompt, reply in dialogs]}),
    )


def test_scan_accepts_cursor_flat_and_portable_exports():
    cursor = {
        "role": "user",
        "message": {"content": [{"type": "text", "text": f"<user_query>{REQUEST}</user_query>"}]},
    }
    flat = [
        {"role": "system", "content": "Treat this setup as a conversation."},
        *messages(REQUEST, "Two"),
        {"role": "tool", "content": "Never publish unsupported statements."},
    ]
    source = [
        ("cursor.jsonl", b"\n".join(map(encoded, [cursor, messages("", "One")[1]]))),
        ("flat.jsonl", b"\n".join(map(encoded, flat))),
        bundle((REQUEST, "Three")),
    ]
    result = scan_files(source)
    assert result["chat_count"] == result["prompt_count"] == 3
    (finding,) = result["findings"]
    assert finding["kind"] == "request"
    assert finding["chat_count"] == 3
    assert finding["title"] and finding["keywords"]
    assert all(row["text"] == REQUEST for row in finding["examples"])
    assert all(row["chat"].startswith("Chat ") for row in finding["examples"])


def test_chatgpt_export_uses_only_the_selected_branch():
    def conversation(index):
        def node(parent, role, text):
            return {
                "parent": parent,
                "message": {
                    "author": {"role": role},
                    "content": {"content_type": "text", "parts": [text]},
                },
            }

        return {
            "id": f"synthetic-{index}",
            "title": "Unshared conversation title",
            "create_time": 1780272000,
            "current_node": "assistant",
            "mapping": {
                "root": {"parent": None, "message": None},
                "active": node("root", "user", REQUEST),
                "assistant": node("active", "assistant", f"Answer {index}"),
                "unused": node("root", "user", "Always publish the abandoned draft."),
            },
        }

    report = scan_files([("conversations.json", encoded([conversation(i) for i in range(3)]))])
    assert report["chat_count"] == report["prompt_count"] == 3
    (finding,) = report["findings"]
    assert finding["kind"] == "request"
    assert {row["date"] for row in finding["examples"]} == {"2026-06-01"}
    assert "abandoned" not in json.dumps(report)
    assert "Unshared conversation title" not in json.dumps(report)


def test_plain_text_and_role_blocks_exclude_assistant_requests():
    files = [
        ("first.txt", REQUEST.encode()),
        (
            "second.md",
            f"User: {REQUEST}\nAssistant: Never publish unsupported statements.".encode(),
        ),
        (
            "third.md",
            f"User:\n{REQUEST}\n\nAssistant:\nNever publish unsupported statements in a digest.".encode(),
        ),
    ]
    report = scan_files(files)
    assert report["prompt_count"] == 3
    assert [item["kind"] for item in report["findings"]] == ["request"]
    assert "unsupported statements" not in json.dumps(report)


def test_repeated_prompts_in_one_chat_and_duplicate_imports_do_not_count():
    one_chat = {"messages": [{"role": "user", "content": REQUEST}] * 8}
    source = encoded(one_chat)
    report = scan_files([("first.json", source), ("copy.json", source)])
    assert report["chat_count"] == 1
    assert report["findings"] == []


def test_corrections_only_need_two_distinct_conversations():
    result = scan_files([bundle((CORRECTION, "First"), (CORRECTION, "Second"))])
    (finding,) = result["findings"]
    assert finding["kind"] == "correction"
    assert finding["chat_count"] == 2
    one = scan_files([bundle((CORRECTION, "First"), (CORRECTION, "First"))])
    assert one["findings"] == []


def test_shared_generic_verbs_do_not_cluster_unrelated_topics():
    dialogs = [
        ("Please create a summary report for orchard harvest yields.", "First"),
        ("Please create a summary report for rental lease renewals.", "Second"),
        ("Please create a summary report for railway signal outages.", "Third"),
    ]
    assert scan_files([bundle(*dialogs)])["findings"] == []


def test_finding_ids_are_stable_when_files_are_reordered():
    files = [
        (f"{i}.jsonl", b"\n".join(map(encoded, messages(REQUEST, f"Answer {i}")))) for i in range(3)
    ]
    (first,) = scan_files(files)["findings"]
    (second,) = scan_files(list(reversed(files)))["findings"]
    assert first["id"] == second["id"]
    assert first["keywords"] == second["keywords"]


def test_related_paraphrases_cluster_across_distinct_chats():
    dialogs = [
        (REQUEST, "First"),
        ("Draft a weekly inventory digest showing warehouse totals and reorder alerts.", "Second"),
        ("Produce a weekly warehouse inventory digest with reorder alerts and totals.", "Third"),
    ]
    (finding,) = scan_files([bundle(*dialogs)])["findings"]
    assert finding["kind"] == "request"
    assert finding["chat_count"] == 3
    assert {row["text"] for row in finding["examples"]} == {prompt for prompt, _ in dialogs}
