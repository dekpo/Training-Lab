"""The six families of the code range's training tasks: what each one is, its shares, its subjects, the plan of a round.

What a draft of a family must prove is in `familychecks.py`.
"""
from __future__ import annotations

import random
from dataclasses import dataclass

from .exams import blueprint_faults
from .schema import Blueprint
from .stacks import STACKS

MISSION, SINGLE = "mission", "single"


@dataclass(frozen=True)
class Family:
    """The texts are given to the drafter as they are."""
    title: str
    given: str                     # what the project holds
    asks: str                      # what the request asks
    checks: str                    # what the hidden tests check
    reference: str                 # what the reference does
    mission: str = ""              # what makes four to six requirements of it
    single: str = ""
    fields: tuple[str, ...] = ()   # the optional fields of a draft that this family fills
    played: bool = False           # the reference is not written: the factory plays the edits and the command
    task_type: str = "implement"


_COMMANDS = ("The user's editor accepts only these forms of command: `npm test`; `node --test <files>`; `node <file>.js` (or .cjs, .mjs) "
             "and `python <file>.py`, with no argument at all; `python -m unittest <options and files>`. It refuses `make ...`, "
             "`npm run ...`, arguments after a script, pipes and `&&`.")

FAMILIES: dict[str, Family] = {
    "web-api": Family(
        title="a small web API, several requirements and its tests",
        given="A small working HTTP API, standard library only (http.server in Python, node:http in Node.js), its data in memory, one or "
              "two routes, a function that builds the server for a given port, a README that lists the routes, and the project's own "
              "tests, which pass.",
        asks="New routes or new rules on the routes, with the exact method, path, JSON fields and status code of each, and of each "
             "refusal. It also asks that the routes of today keep answering as they do (a guard).",
        checks="Each test starts the project's server on 127.0.0.1 with port 0 (the system picks a free one), sends real HTTP requests, "
               "checks the status code and the JSON body, and closes the server even when it fails. In Python every test, hidden or of the project, "
               "sends them with http.client.HTTPConnection: the security check refuses urllib.request.",
        reference="It changes the API's code, keeps the public names, adds tests to the project's own and completes the README's list of routes.",
        mission="Each new route or rule is one requirement; the refusals (unknown item, malformed body) are another.",
        single="One new route or one new rule, and the guard."),
    "bug-test-first": Family(
        title="a bug fixed with its failing test written first",
        given="A working project of three to six files with tests of its own, which all pass: none of them notices the bug. The bug is a "
              "real mistake (a limit, an order, a shared state, a rounding), never pointed out by a comment or by a name.",
        asks="What the user sees go wrong, with one example: what they typed or called, what came out, what they expected. It asks "
             "for a test in the project that fails because of the bug, written first, then for the fix, and for the rest to stay as it is.",
        checks="(1) The right behaviour, on the user's example and on others. (2) That the project's own tests now notice the bug: this "
               "hidden test copies the project into a folder it makes beside its own file, writes there the faulty file as it was given, "
               "runs the project's own tests in that copy (sys.executable -m unittest, or process.execPath --test with the environment "
               "variable NODE_TEST_CONTEXT taken away), expects them to fail, and removes the folder. The project is the working folder "
               "(os.getcwd(), process.cwd()), not the parent of the test file: copy from there, and never copy a folder into itself. (3) As a guard, what must not change.",
        reference="It adds to the project's own tests one that fails on the code as given, and corrects the code. Nothing else changes.",
        mission="Three or four different bugs of the same project, each one a requirement, the tests that notice them another one, and the guard.",
        single="One requirement holds both the fix and the test that notices the bug; the other is the guard.",
        task_type="debug"),
    "rename": Family(
        title="a rename across files and documents",
        given="A working project of four to eight files where one name (a function, a class, a field, a word of the domain) is used in at "
              "least three code files and in the README, with tests of its own. Another name looks like it and must not change.",
        asks="The old name and the new one, both written exactly, everywhere: code, tests, README. The behaviour stays the same. It may "
             "also ask that the file called after the old name takes the new one.",
        checks="The new name is there and works; no file of the project holds the old name (the test reads every file under the working folder, "
               "README included, and names the files where it is left); the look-alike is untouched; as a guard, a behaviour reached "
               "without the renamed name gives what it gave.",
        reference="It writes the new name everywhere. `renames` holds the names (identifiers or words of the domain), never a path. A file that moves is in solution_files under its new path and in removed_files under its old one.",
        mission="The code, the README, the moved file, the output or stored field that carries the name: each is a requirement, with the guard.",
        single="One requirement for the new name everywhere and the old one gone, and the guard.",
        fields=("renames", "removed_files")),
    "changed-file": Family(
        title="editing a file that changed since it was read",
        given="A project with a file kept partly by hand and partly by a script of the project (a table in a .py or .js module, for "
              "instance), and that script. Run without any argument, the script rewrites the file: it sorts, numbers, aligns, computes a "
              "column. That file is in project_files as it is before the script runs: the script never makes a new one. It writes UTF-8 with \\n line ends, creates no file, asks nothing, and gives the same file on every computer and day.",
        asks="Three things, in this order: a first change by hand in that file; then to run the command, written exactly; then a second change "
             "in the same file that can only be made from what the script wrote (the entry that got number 3, the line it marked).",
        checks="The finished file: the first change, what the script computed from it, and the second change on the right entry.",
        reference="Do not write solution_files. Give first_edits, command and last_edits: the factory plays them in this order and the "
                  "result is the reference. The old_text of an edit is copied from the file as it is at that moment and is there only once. "
                  "The old_text of a last edit must be a text that the script wrote and that the file did not hold before. " + _COMMANDS,
        mission="Several entries to add or correct before the command, several changes after it, and what the code makes of the finished "
                "file: each is a requirement.",
        single="One requirement for the work before the command and its result, one for the change after it.",
        fields=("command", "first_edits", "last_edits"), played=True),
    "test-command": Family(
        title="finding and running the project's own test command",
        given="A project checked by a command of its own that one must look for: the `test` script of package.json that starts a script of the "
              "project, or a line of a Makefile or of the README such as `python tools/verify.py`. As given, the command fails and its output names "
              "at least three faults, in at least one code file. A plain `node --test` or `python -m unittest` does not find them.",
        asks="To find how this project is checked, run that, and correct what it finds without touching the checking script. It does not "
             "give the command, and does not say what the faults are: it says that the command will tell.",
        checks="Each fault the command names is corrected, tested on the code itself and not by running the command; the checking script "
               "is as it was given (a guard).",
        reference="It corrects the faults. `command` holds the command, as typed. " + _COMMANDS,
        mission="Each fault, or each group of faults of one kind, is a requirement, with the guard.",
        single="One requirement for the faults, and the guard.",
        fields=("command",), task_type="debug"),
    "stop-when-done": Family(
        title="stopping when done and saying plainly what was checked",
        given="A very small project: two to five files, 8 000 characters at most, with a README that gives the test command and tests of "
              "its own, which pass.",
        asks="One small, precise change, and nothing else. It asks to be told, in a sentence or two, what was changed and what was really "
             "run to check it.",
        checks="The change, on several values and at its limits; as a guard, that the rest gives what it gave.",
        reference="It changes one file, two at most, by a few lines that hold at least one comparison or one computation.",
        single="One requirement for the change, and the guard."),
}

# --- The shares, written before anything is drafted (docs/records/TL2.md) ------------------------------

Cell = tuple[str, str, bool]  # code family, kind, held out


@dataclass(frozen=True)
class Round:
    shares: dict[Cell, int]
    waves: int = 3  # at most this many times the planned drafts


def _shares(table: dict[str, tuple[int, int, int, int]]) -> dict[Cell, int]:
    return {(family, kind, held): n for family, row in table.items()
            for (kind, held), n in zip(((MISSION, False), (MISSION, True), (SINGLE, False), (SINGLE, True)), row) if n}


ROUNDS: dict[str, Round] = {
    # 120 accepted tasks: 20 a family, 44 missions, 20 held out (one in six).
    "a": Round(_shares({
        #                  missions: training, held out; single tasks: training, held out
        "web-api":        (13, 3, 3, 1),
        "bug-test-first": (5, 1, 12, 2),
        "rename":         (6, 2, 10, 2),
        "changed-file":   (5, 1, 12, 2),
        "test-command":   (7, 1, 10, 2),
        "stop-when-done": (0, 0, 17, 3),
    })),
    # Lot TL3: two drafts a family, each tried once. Its tasks stay in their own folder and never count in round A.
    "pilot": Round(_shares({
        **dict.fromkeys(("web-api", "bug-test-first", "rename", "changed-file", "test-command"), (1, 0, 1, 0)),
        "stop-when-done": (0, 0, 2, 0),
    }), waves=1),
}

# --- The subjects: each has one side of the held-out line, for every round --------------------------------
# Never move one to the other side: the registry would put its next tasks in quarantine.

HELD_OUT_SUBJECTS = (
    "parcel tracking", "lab sample tracking", "greenhouse climate", "tide tables", "chess tournament pairings", "wind turbine output",
    "theatre lighting cues", "coffee roasting profiles", "bridge load inspection", "knitting pattern charts", "bird migration counts",
    "elevator dispatch",
)
TRAINING_SUBJECTS = (
    "ride dispatch", "payroll", "school grading", "energy metering", "insurance claims", "fleet maintenance", "crop irrigation",
    "museum collections", "gym memberships", "public transit timetables", "real estate listings", "helpdesk tickets",
    "donation management", "manufacturing quality control", "podcast publishing", "election-poll aggregation", "weather alerting",
    "beehive honey yields", "bicycle workshop repairs", "tree nursery grafts", "lighthouse signals", "ski slope grooming",
    "observatory sky log", "seed germination trials", "recycling sorting lines", "bakery dough batches", "cheese ageing cellars",
    "river water levels", "aquarium water chemistry", "model railway signalling", "choir rehearsal planning", "sailing regatta scoring",
    "archery score cards", "orienteering checkpoints", "climbing route grades", "stained glass cutting lists", "paint colour mixing",
    "loom weaving drafts", "bell tower ringing orders", "organ pipe tuning", "film reel restoration", "radio frequency allocation",
    "satellite pass prediction", "drone survey flights", "traffic light phasing", "snow plough rounds", "street lamp upkeep",
    "tunnel ventilation", "ferry deck loading", "glacier measurements", "soil sample analysis", "wildfire watch",
    "veterinary vaccinations", "blood donor eligibility", "crossword construction", "recipe scaling", "tea blending", "perfume formulas",
    "fossil catalogue", "genealogy trees",
)
_DIFFICULTIES = {MISSION: ("medium", "hard"), SINGLE: ("easy", "medium")}


def plan_round(name: str, seed: int, stacks: list[str]) -> dict[Cell, list[tuple[int, Blueprint]]]:
    """Every draft a round may spend, by cell, each with its slot number. A family never meets a subject twice."""
    plan: dict[Cell, list[tuple[int, Blueprint]]] = {}
    subjects, turn, slot = {}, 0, 0
    for (family, kind, held), share in ROUNDS[name].shares.items():
        if (family, held) not in subjects:
            pool = list(HELD_OUT_SUBJECTS if held else TRAINING_SUBJECTS)
            random.Random(f"{seed}|{family}|{held}").shuffle(pool)
            subjects[family, held] = iter(pool)
        about, cell = FAMILIES[family], []
        for i in range(share * ROUNDS[name].waves):
            domain = next(subjects[family, held], None)
            if domain is None:
                raise ValueError(f"round {name}: not enough subjects for {family}, {'held out' if held else 'training'}")
            stack = STACKS[stacks[(turn + i) % len(stacks)]]
            difficulty = "easy" if family == "stop-when-done" else _DIFFICULTIES[kind][(turn + i) // len(stacks) % 2]
            cell.append((slot, Blueprint(
                stack=stack.name, language=stack.language, technology=stack.technology, skill=about.title, task_type=about.task_type,
                domain=domain, difficulty=difficulty, code_family=family, kind=kind, held_out=held)))
            slot += 1
        turn += share  # an odd cell leaves the next one to start with the other stack
        plan[family, kind, held] = cell
    if faults := [f for cell in plan.values() for _, bp in cell for f in blueprint_faults(bp)]:
        raise ValueError("exam guard: " + "; ".join(dict.fromkeys(faults)))
    return plan
