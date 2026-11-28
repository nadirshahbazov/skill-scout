"""Remove common identifiers before extracting any evidence or keywords."""

import re
import unicodedata

REDACTED = "[REDACTED]"

_VALUE = r"""(?:"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|[^\s,;}'"\]]+)"""
_PERSONAL_VALUE = r"""(?:"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|[^\n,;}'"\]]+)"""
_PATTERNS = tuple(
    re.compile(pattern, flags)
    for pattern, flags in (
        (
            r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----.*?(?:-----END [A-Z0-9 ]*PRIVATE KEY-----|\Z)",
            re.S,
        ),
        (r"""(?<!\w)[a-z][a-z0-9+.-]*://[^\s<>"'`]+""", re.I),
        (
            r"""\bauthorization["']?[ \t]*[:=][ \t]*["']?(?:bearer|basic)[ \t]+[A-Za-z0-9._~+/=-]+""",
            re.I,
        ),
        (r"\bbearer[ \t]+[A-Za-z0-9._~+/=-]+", re.I),
        (
            r"""(?<!\w)["']?(?:[a-z0-9]+[_-])*"""
            r"""(?:password|passwd|pwd|secret(?:[_-]?key)?|access[_-]?token|refresh[_-]?token|token|"""
            r"""api[_-]?key|client[_-]?secret|authorization|credential)["']?[ \t]*[:=][ \t]*"""
            + _VALUE,
            re.I,
        ),
        (
            r"""(?<!\w)["']?(?:full[ _-]?name|first[ _-]?name|last[ _-]?name|name|(?:street[ _-]?)?address|"""
            r"""e[- ]?mail|phone(?:[ _-]?number)?|ssn|social[ _-]?security(?:[ _-]?number)?|"""
            r"""national[ _-]?id|credit[ _-]?card|card[ _-]?number|date[ _-]?of[ _-]?birth|dob)"""
            r"""["']?[ \t]*[:=][ \t]*""" + _PERSONAL_VALUE,
            re.I,
        ),
        (r"\beyJ[A-Za-z0-9_-]{6,}\.[A-Za-z0-9_-]{6,}\.[A-Za-z0-9_-]{6,}\b", 0),
        (
            r"(?<!\w)(?:sk-(?:proj-|ant-)?|github_pat_|gh[opurs]_|xox[abprs]-|"
            r"AKIA|ASIA|AIza|glpat-|hf_|npm_|pypi-|xapp-)[A-Za-z0-9_-]{14,}(?!\w)",
            0,
        ),
        (
            r"""["'](?:~[\\/]|[a-z]:[\\/]|\\\\|/)[^"'\n]+["']""",
            re.I,
        ),
        (
            r"""(?<!\w)(?:[a-z]:[\\/]|\\\\)(?:[^\\/\n<>|:*?"'\t]+[\\/])*[^\s<>|:*?"'`;,\])]+""",
            re.I,
        ),
        (r"""(?<![\w.])(?:~/|/)(?=[^/\s])[^\s<>"'`;,\])]+""", 0),
        (r"(?<![\w.+-])[\w.+%-]+@[\w-]+(?:\.[\w-]+)+", 0),
        (r"(?<!\d)\d{3}-\d{2}-\d{4}(?!\d)", 0),
        (r"(?<!\w)(?:\+\d{1,3}[- .]?)?(?:\(\d{3}\)|\d{3})[- .]?\d{3}[- .]\d{4}(?!\w)", 0),
        (r"(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?![\w.])", 0),
        (r"(?<!\w)[A-Fa-f0-9]{32,}(?!\w)", 0),
        (r"(?<![\w/-])[A-Za-z0-9_+/=-]{40,}(?![\w/-])", 0),
    )
)


def normalize(text: str) -> str:
    """Fold compatibility characters and discard invisible controls."""
    text = unicodedata.normalize("NFKC", text).replace("\r\n", "\n").replace("\r", "\n")
    return "".join(
        char for char in text if char in "\t\n" or not unicodedata.category(char).startswith("C")
    )


def redact(text: str) -> str:
    text = normalize(text)
    for pattern in _PATTERNS:
        text = pattern.sub(REDACTED, text)
    return " ".join(text.split())
