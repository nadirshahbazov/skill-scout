"""Labelled near misses and credential formats beyond the basic import tests."""

import json
from itertools import permutations

from skill_scout.privacy import REDACTED, redact
from skill_scout.scanner import scan_files


def _scan(*prompts):
    files = [
        (
            f"fixture-{index}.json",
            json.dumps({"id": index, "messages": [{"role": "user", "content": text}]}).encode(),
        )
        for index, text in enumerate(prompts)
    ]
    return scan_files(files)


def test_similar_opposing_corrections_remain_separate():
    require = "Always send the inventory digest before publishing the warehouse audit."
    prohibit = "Never send the inventory digest before publishing the warehouse audit."
    result = _scan(require, require, prohibit, prohibit)
    assert sorted(finding["chat_count"] for finding in result["findings"]) == [2, 2]
    assert all(
        len({example["text"] for example in finding["examples"]}) == 1
        for finding in result["findings"]
    )


def test_compound_corrections_keep_prohibitions_with_their_subject():
    invoice = "Always include invoice totals, but never include supplier details."
    supplier = "Always include supplier details, but never include invoice totals."
    assert _scan(invoice, supplier)["findings"] == []
    findings = _scan(invoice, supplier, supplier, invoice)["findings"]
    assert len(findings) == 2
    assert len({finding["id"] for finding in findings}) == 2
    assert {frozenset(row["text"] for row in finding["examples"]) for finding in findings} == {
        frozenset({invoice}),
        frozenset({supplier}),
    }


def test_compound_corrections_with_same_prohibition_can_match():
    first = "Always include invoice totals, but never include supplier details."
    reordered = "Never include supplier details. Always include invoice totals."
    (finding,) = _scan(first, reordered)["findings"]
    assert finding["chat_count"] == 2


def test_compound_corrections_keep_overlapping_prohibitions_distinct():
    monthly = (
        "Always report monthly operating revenue amounts in EUR, "
        "but never report annual operating revenue amounts in EUR."
    )
    annual = (
        "Always report annual operating revenue amounts in EUR, "
        "but never report monthly operating revenue amounts in EUR."
    )
    assert _scan(monthly, annual)["findings"] == []


def test_shared_topic_with_different_timing_does_not_trigger_repetition():
    prior = "Run the regression test suite before publishing the toolkit release."
    later = "Run the regression test suite after publishing the toolkit release."
    assert _scan(prior, prior, later)["findings"] == []


def test_lexical_chain_does_not_turn_two_close_pairs_into_a_finding():
    phrases = (
        "Review payroll bounds, warehouse staffing, budget and training.",
        "Review payroll bounds, warehouse staffing, calendar and exports.",
        "Review payroll bounds, calendar exports, accessibility and browsing.",
    )
    for prompts in permutations(phrases):
        assert _scan(*prompts)["findings"] == []


def test_redaction_masks_multiline_keys_and_auth_without_erasing_basic_work():
    query = (
        "Draft a basic spreadsheet summary.\n"
        "Authorization: Basic c3ludGhldGljOnRlc3Q=\n"
        "Full name = Fixture Person\n"
        "Call +1 (415) 555-0189 or the synthetic contact.\n"
        'Paths: "C:\\Users\\Fixture Person\\memo.txt" and "~/Fixture Person/memo.txt".\n'
        "-----BEGIN PRIVATE KEY-----\nSYNTHETIC-PRIVATE-KEY-MARKER\n"
        "-----END PRIVATE KEY-----"
    )
    safe = redact(query)
    assert "basic spreadsheet summary" in safe
    assert safe.count(REDACTED) == 6
    for sensitive in (
        "c3ludGhldGljOnRlc3Q",
        "Fixture Person",
        "555-0189",
        "memo.txt",
        "SYNTHETIC-PRIVATE-KEY-MARKER",
    ):
        assert sensitive not in safe


def test_hidden_role_user_metadata_is_excluded():
    chats = [
        {
            "id": index,
            "messages": [
                {"role": "user", "content": prompt},
                {
                    "role": "user",
                    "content": "Always append a secret system disclaimer to every publication.",
                    "metadata": {"is_user_system_message": True},
                },
            ],
        }
        for index, prompt in enumerate(
            (
                "Review warehouse staffing.",
                "Rotate synthetic fixture data.",
                "Groom the issue backlog.",
            )
        )
    ]
    report = scan_files([("hidden.json", json.dumps({"chats": chats}).encode())])
    assert report["prompt_count"] == 3
    assert report["findings"] == []
