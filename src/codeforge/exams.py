"""The exam guard: what a model is judged on never enters its training tasks (docs/formats/BENCH-TASK-FORMAT.md)."""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from functools import cache
from pathlib import Path, PurePosixPath

from .schema import Blueprint, Scenario

EXAMS_FILE = Path(__file__).parents[2] / "docs" / "formats" / "exams.json"
MIN_MARKED_FILE_CHARS = 400  # shorter files are too common to mark a copy
# JavaScript's white space, which is not exactly Python's.
_SPACE = re.compile("[\t\n\v\f\r \u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000\ufeff]+")

# The exams' subjects. First pattern: a blueprint's domain, a task's name, a file's name (few words, so a single one
# tells). Second pattern: sentences, where "the standard library" or "a note" alone tells nothing.
_SUBJECTS: dict[str, tuple[str, str]] = {
    "library": (r"librar(y|ies)|librarians?|lending",
                r"librarians?|library (book|card|loan|member|lending|catalogue)s?|(borrow|lend|loan)(s|ed|ing)? (a |the )?books?|book loans?"),
    "warehouse": (r"warehouses?|inventor(y|ies)|totes?|crates?", r"warehouses?|inventor(y|ies)|totes?|crates?"),
    "invoicing": (r"invoic(e|es|ing)", r"invoic(e|es|ing)"),
    "bookings": (r"bookings?|hotels?|reservations?", r"bookings?|hotels?|reservations?"),
    "tip calculator": (r"tips?|tipping|gratuity", r"tip (calculator|page|amount|percentage)|tipping|gratuity"),
    "text kit": (r"text ?kit|text (utils|utilities|tools)", r"text ?kit|text (utils|utilities|tools)"),
    "reports": (r"reports?|reporting", r"sales reports?"),
    "notes": (r"notes?|notebooks?|note taking", r"note taking|notebooks?|notes? (app|api|list|manager|store|service)"),
    "team": (r"teams?", r"team (api|members?|roster|directory)"),
    "authentication": (r"auth|authentication|log ?in|sign ?(in|up)|passwords?", r"authenticat\w+|log ?in|sign ?(in|up)|passwords?"),
    "durations": (r"durations?", r"(pars|format|convert)\w* (a |the )?durations?|durations? (parser|formatter|format|string|text)s?"),
    "newsletter": (r"newsletters?|mailing lists?", r"newsletters?|mailing lists?"),
    "attachments": (r"attachments?", r"attachments?"),
}


def text_hash(text: str) -> str:
    """The `text_hash` of the format's document: NFC, lower case, trimmed, one space for each run of white space."""
    plain = _SPACE.sub(" ", unicodedata.normalize("NFC", text).lower()).strip(" ")
    return hashlib.sha256(plain.encode()).hexdigest()


def file_hash(text: str) -> str:
    return hashlib.sha256(text.replace("\r\n", "\n").encode()).hexdigest()


@cache
def _marks() -> tuple[dict[str, str], dict[str, str], frozenset[str]]:
    """Hashes of texts, hashes of files, names: each with the exam it belongs to. No file, no guard: it raises."""
    exams = json.loads(EXAMS_FILE.read_text(encoding="utf-8"))
    if exams.get("format") != 1:
        raise ValueError(f"{EXAMS_FILE}: unknown format {exams.get('format')!r}")
    texts = {q["hash"]: "a question of the panel" for q in exams["questions"]["texts"]}
    files = {}
    for task in exams["tasks"]:
        label = f"exam task {task['number']}"
        texts |= {h: label for h in (task["request"], *task["requirements"])}
        files |= {h: label for h in task["files"].values()}
    return texts, files, frozenset(task["name"] for task in exams["tasks"])


def _words(text: str) -> str:
    """`src/tipPage_v2.js` and `tip-page` both read as words: a name hides no subject."""
    return re.sub(r"[\W_\d]+", " ", re.sub(r"(?<=[a-z])(?=[A-Z])", " ", text)).lower()


def subjects(text: str, sentences: bool = False) -> list[str]:
    """The exam subjects a name (or, with `sentences`, a text) is about."""
    words = _words(text)
    return [name for name, rules in _SUBJECTS.items() if re.search(rf"\b(?:{rules[sentences]})\b", words)]


def blueprint_faults(bp: Blueprint) -> list[str]:
    return [f"the domain {bp.domain!r} is an exam subject ({name})" for name in subjects(bp.domain)]


SUBJECT_NAMES = tuple(_SUBJECTS)


def _written(sc: Scenario) -> dict[str, str]:
    return {"the title": sc.title, "the request": sc.request,
            **{f"the label of R{i}": r.label for i, r in enumerate(sc.requirements, 1)}}


def subject_faults(sc: Scenario) -> list[str]:
    """The exam subjects named by a scenario's texts and paths."""
    faults = [f"{where} is about an exam subject ({subject})" for where, text in _written(sc).items()
              for subject in subjects(text, sentences=True)]
    faults += [f"the path {f.path} names an exam subject ({subject})"
               for group in (sc.project_files, sc.solution_files, sc.test_files) for f in group
               for part in PurePosixPath(f.path).parts for subject in subjects(part.split(".")[0])]
    return list(dict.fromkeys(faults))


def exam_faults(sc: Scenario, name: str = "") -> list[str]:
    """Every reason to keep a scenario out of the training tasks, `name` being the one its task would have."""
    texts, files, names = _marks()
    faults = blueprint_faults(sc.blueprint) + subject_faults(sc)
    faults += [f"{where} is the text of {found}" for where, text in _written(sc).items() if (found := texts.get(text_hash(text)))]
    if name in names:
        faults.append(f"the name {name!r} is an exam's")
    for group in (sc.project_files, sc.solution_files, sc.test_files):
        for f in group:
            if len(f.content) >= MIN_MARKED_FILE_CHARS and (found := files.get(file_hash(f.content))):
                faults.append(f"{f.path} is a file of {found}")
    return list(dict.fromkeys(faults))
