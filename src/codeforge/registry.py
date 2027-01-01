"""SQLite store of every attempt, accepted or not, plus permanent split assignments."""
from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
from collections import Counter
from pathlib import Path

from .dedup import NEAR_DUPLICATE, RELATED, compare
from .schema import Scenario, Status

SPLITS = (("train", 80), ("validation", 10), ("test", 10))


def split_for(family: str) -> str:
    bucket = int(hashlib.sha256(family.encode()).hexdigest(), 16) % 100
    for name, share in SPLITS:
        if bucket < share:
            return name
        bucket -= share
    return "test"


class Registry:
    def __init__(self, home: str | Path):
        Path(home).mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.db = sqlite3.connect(Path(home) / "registry.db", check_same_thread=False)
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS scenarios(
              id TEXT PRIMARY KEY, campaign TEXT, slot INTEGER, status TEXT, family TEXT, split TEXT,
              stack TEXT, difficulty TEXT, quality REAL, signature TEXT, body TEXT);
            CREATE TABLE IF NOT EXISTS family_split(family TEXT PRIMARY KEY, split TEXT);
            CREATE TABLE IF NOT EXISTS slots(campaign TEXT, slot INTEGER, PRIMARY KEY(campaign, slot));
        """)

    def done_slots(self, campaign: str) -> set[int]:
        with self.lock:
            return {r[0] for r in self.db.execute("SELECT slot FROM slots WHERE campaign=?", (campaign,))}

    def finish_slot(self, campaign: str, slot: int) -> None:
        with self.lock, self.db:
            self.db.execute("INSERT OR IGNORE INTO slots VALUES(?,?)", (campaign, slot))

    def _live(self):
        query = "SELECT id, split, signature FROM scenarios WHERE status IN ('validated','unverified')"
        return ((i, split, json.loads(sig)) for i, split, sig in self.db.execute(query).fetchall())

    def duplicate_of(self, signature: dict, ignore: str = "") -> str | None:
        with self.lock:
            return next((i for i, _, other in self._live()
                         if i != ignore and compare(signature, other) >= NEAR_DUPLICATE), None)

    def add(self, sc: Scenario, campaign: str, slot: int, signature: dict) -> str:
        """Store and assign a split atomically. Returns the split ('' when the sample is not usable)."""
        with self.lock, self.db:
            status, split, family = sc.validation.status, "", sc.blueprint.family
            if status in (Status.VALIDATED, Status.UNVERIFIED):
                if self.duplicate_of(signature, sc.id):
                    status = sc.validation.status = Status.DUPLICATE
                else:
                    planned = {None: "", True: "validation", False: "train"}[sc.blueprint.held_out]
                    split = self._assign(family, signature, sc.id, planned)
            self.db.execute("INSERT OR REPLACE INTO scenarios VALUES(?,?,?,?,?,?,?,?,?,?,?)", (
                sc.id, campaign, slot, status.value, family, split, sc.blueprint.stack, sc.blueprint.difficulty,
                sc.quality_score, json.dumps(signature), sc.model_dump_json()))
            return split

    def _assign(self, family: str, signature: dict, own_id: str, planned: str = "") -> str:
        """`planned`: the side the blueprint's subject has in families.py; a split already stored is never changed."""
        row = self.db.execute("SELECT split FROM family_split WHERE family=?", (family,)).fetchone()
        if row and planned and row[0] != planned:
            return "quarantine"
        row = row or ((planned,) if planned else None)
        related = {split for i, split, other in self._live()
                   if i != own_id and split and compare(signature, other) >= RELATED}
        if len(related) > 1 or (row and related and row[0] not in related):
            return "quarantine"  # would bridge two splits: keep it out of every export
        split = row[0] if row else (related.pop() if related else split_for(family))
        self.db.execute("INSERT OR IGNORE INTO family_split VALUES(?,?)", (family, split))
        return split

    def accepted(self, campaign: str) -> Counter:
        """How many tasks each cell (code family, kind, held out) of a campaign's round holds."""
        query = """SELECT json_extract(body, '$.blueprint.code_family'), json_extract(body, '$.blueprint.kind'),
                          json_extract(body, '$.blueprint.held_out') FROM scenarios
                   WHERE campaign=? AND status='validated' AND split IN ('train', 'validation')"""
        with self.lock:
            return Counter((family, kind, bool(held)) for family, kind, held in self.db.execute(query, (campaign,)))

    def query(self, statuses=("validated",), split: str | None = None, stacks=None, difficulties=None,
              min_quality: float = 0.0) -> list[tuple[Scenario, str]]:
        with self.lock:
            rows = self.db.execute("SELECT body, split, status, stack, difficulty, quality FROM scenarios ORDER BY id").fetchall()
        return [(Scenario.model_validate_json(body), sp) for body, sp, status, stack, diff, quality in rows
                if status in statuses and (split is None or sp == split) and (not stacks or stack in stacks)
                and (not difficulties or diff in difficulties) and quality >= min_quality]

    def stats(self) -> list[tuple]:
        with self.lock:
            return self.db.execute("SELECT stack, status, split, COUNT(*) FROM scenarios GROUP BY 1,2,3 ORDER BY 1,2,3").fetchall()
