"""Skill Scout command line."""

import argparse
import json
import sys
from importlib.metadata import version
from pathlib import Path

import uvicorn
from pydantic import ValidationError

from .demo import demo_files


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="skill-scout",
        description="Find repeated instructions across chats you choose to scan.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {version('skill-scout')}")
    commands = parser.add_subparsers(dest="command", required=True)
    serve = commands.add_parser("serve", help="Open the local browser interface")
    serve.add_argument("--port", type=int, default=8765, help="Loopback port (default %(default)s)")
    demo = commands.add_parser("demo", help="Scan bundled fictional transcripts")
    demo.add_argument("--json", action="store_true", help="Print a JSON report")
    scan = commands.add_parser("scan", help="Scan explicitly selected files")
    scan.add_argument("files", nargs="+", type=Path)
    scan.add_argument("--json", action="store_true", help="Print a JSON report")
    export = commands.add_parser("export", help="Write your reviewed draft as name/SKILL.md")
    export.add_argument("--name", required=True, help="Lowercase hyphenated skill name")
    export.add_argument("--description", required=True, help="What it does and when to use it")
    export.add_argument("--instructions-file", required=True, type=Path, help="UTF-8 Markdown body")
    export.add_argument(
        "--output-dir", required=True, type=Path, help="Parent for the new skill folder"
    )
    return parser


def _read(path: Path, limit: int) -> bytes:
    if not path.is_file():
        raise ValueError("Select a regular file.")
    with path.open("rb") as source:
        data = source.read(limit + 1)
    if len(data) > limit:
        raise ValueError("A selected file exceeds the size limit.")
    return data


def _selected_files(paths: list[Path]) -> list[tuple[str, bytes]]:
    from .inputs import MAX_FILE_BYTES, MAX_FILES, MAX_TOTAL_BYTES

    if len(paths) > MAX_FILES:
        raise ValueError(f"Select up to {MAX_FILES} files.")
    remaining = MAX_TOTAL_BYTES
    inputs = []
    for path in paths:
        data = _read(path, min(MAX_FILE_BYTES, remaining))
        remaining -= len(data)
        inputs.append((path.name, data))
    return inputs


def _print_report(report: dict, as_json: bool) -> None:
    if as_json:
        print(json.dumps(report, ensure_ascii=True, indent=2))
        return
    findings = report["findings"]
    print(f"{report['chat_count']} distinct chats · {report['prompt_count']} user prompts")
    if not findings:
        print("No repeated patterns matched the current thresholds.")
    for finding in findings:
        print(f"- {finding['title']} ({finding['chat_count']} chats)")
        for example in finding["examples"]:
            print(f"    {example['chat']}: {example['text']}")


def _write_skill(args: argparse.Namespace) -> None:
    from .drafts import SkillDraft, render_skill

    draft = SkillDraft(
        name=args.name,
        description=args.description,
        instructions=_read(args.instructions_file, 50_000).decode("utf-8-sig"),
    )
    markdown = render_skill(draft)
    parent = args.output_dir / draft.name
    if parent.is_symlink():
        raise ValueError("Choose an output folder without a linked skill directory.")
    parent.mkdir(parents=True, exist_ok=True)
    destination = parent / "SKILL.md"
    with destination.open("x", encoding="utf-8", newline="\n") as output:
        output.write(markdown)
    print(destination)


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    if args.command == "serve":
        if not 1 <= args.port <= 65535:
            parser.error("Port must be between 1 and 65535.")
        print(f"Skill Scout runs locally at http://127.0.0.1:{args.port}", flush=True)
        uvicorn.run(
            "skill_scout.app:create_app",
            factory=True,
            host="127.0.0.1",
            port=args.port,
            access_log=False,
        )
        return 0
    from .scanner import InputError, scan_files

    try:
        if args.command == "export":
            _write_skill(args)
        else:
            inputs = demo_files() if args.command == "demo" else _selected_files(args.files)
            _print_report(scan_files(inputs), args.json)
    except InputError as error:
        print(str(error), file=sys.stderr)
        return 2
    except ValidationError as error:
        fields = ", ".join(str(item["loc"][0]) for item in error.errors())
        print(f"Check the draft fields: {fields}.", file=sys.stderr)
        return 2
    except UnicodeError:
        print("Use UTF-8 text.", file=sys.stderr)
        return 2
    except FileExistsError:
        print(
            "That skill already has a SKILL.md. Choose a different output directory or name.",
            file=sys.stderr,
        )
        return 2
    except OSError:
        print("Check that the selected files and output directory are accessible.", file=sys.stderr)
        return 2
    except ValueError as error:
        print(str(error), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
