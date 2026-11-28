"""Packaged fictional transcripts for the offline demo."""

from importlib.resources import files


def demo_files() -> list[tuple[str, bytes]]:
    directory = files("skill_scout").joinpath("demo_data")
    return [
        (entry.name, entry.read_bytes())
        for entry in sorted(directory.iterdir(), key=lambda item: item.name)
        if entry.name.endswith(".jsonl")
    ]
