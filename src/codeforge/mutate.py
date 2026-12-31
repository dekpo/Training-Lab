"""Small language-agnostic mutation testing: do the tests notice deliberate bugs?"""
from __future__ import annotations

import random
import re

_SWAPS = {
    " == ": " != ", " != ": " == ", " === ": " !== ", " !== ": " === ",
    " <= ": " < ", " >= ": " > ", " < ": " <= ", " > ": " >= ",
    " + ": " - ", " - ": " + ", " && ": " || ", " || ": " && ",
    " and ": " or ", " or ": " and ", " AND ": " OR ", " OR ": " AND ",
    "True": "False", "False": "True", "true": "false", "false": "true",
    " += ": " -= ", " -= ": " += ", " ASC": " DESC", " DESC": " ASC",
    " -eq ": " -ne ", " -ne ": " -eq ", " -lt ": " -le ", " -gt ": " -ge ",
    "SUM(": "MAX(", "COUNT(": "MAX(", " LEFT JOIN ": " JOIN ",
}
_PATTERN = re.compile("|".join(
    (rf"\b{re.escape(k)}\b" if k.isalpha() else re.escape(k)) for k in sorted(_SWAPS, key=len, reverse=True)))
_NUMBER = re.compile(r"(?<![\w.$])([1-9]\d{0,4}|0)(?![\w.])")


def _blank(code: str, comment: tuple[str, ...]) -> str:
    """Same length as code, with strings and comments blanked so they are never mutated."""
    parts = [r'"""[\s\S]*?"""', r"'''[\s\S]*?'''", r'"(?:\\.|[^"\\\n])*"', r"'(?:\\.|[^'\\\n])*'",
             r"`(?:\\.|[^`\\])*`", r"/\*[\s\S]*?\*/"]
    parts += [re.escape(c) + r"[^\n]*" for c in comment]
    return re.sub("|".join(parts), lambda m: re.sub(r"[^\n]", "\x01", m.group()), code)


def mutants(files: dict[str, str], comment: tuple[str, ...], limit: int = 8, seed: int = 0):
    """Yield (label, mutated_files). One change per mutant."""
    sites = []
    for path, code in files.items():
        masked = _blank(code, comment)
        for m in _PATTERN.finditer(masked):
            sites.append((path, m.start(), m.end(), _SWAPS[m.group()]))
        for m in _NUMBER.finditer(masked):
            sites.append((path, m.start(), m.end(), str(int(m.group()) + 1)))
    random.Random(seed).shuffle(sites)
    for path, start, end, new in sites[:limit]:
        code = files[path]
        line = code.count("\n", 0, start) + 1
        yield f"{path}:{line} {code[start:end].strip()}->{new.strip()}", {**files, path: code[:start] + new + code[end:]}
