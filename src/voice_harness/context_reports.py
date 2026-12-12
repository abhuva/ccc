"""Local observations and deterministic, bounded snapshots for a selected audience."""

from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import re
import sqlite3
import time


@dataclass(frozen=True)
class Observation:
    source: str
    key: str
    text: str
    observed: int
    lifetime: int
    priority: int = 0
    share: bool = False
    audience: str = ""

    @property
    def expires(self):
        return self.observed + self.lifetime

    def line(self):
        stamp = datetime.fromtimestamp(self.observed, timezone.utc).strftime("%m-%d %H:%MZ")
        return f"{stamp} {self.text}"


class ContextStore:
    def __init__(self, directory):
        directory.mkdir(parents=True, exist_ok=True)
        self.path = directory / "context.sqlite3"
        with self.connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS observation (
                    source TEXT, key TEXT, text TEXT, observed INTEGER, lifetime INTEGER,
                    priority INTEGER, share INTEGER, audience TEXT,
                    PRIMARY KEY (source, key, audience)
                );
                CREATE TABLE IF NOT EXISTS publication (
                    destination TEXT PRIMARY KEY, version INTEGER, pending INTEGER, slots TEXT
                );
            """)

    @contextmanager
    def connect(self):
        with closing(sqlite3.connect(self.path, timeout=2)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            yield db

    def observe(self, fact):
        now = int(time.time())
        if (not all(re.fullmatch(r"[a-zA-Z0-9._-]{1,100}", s) for s in (fact.source, fact.key))
                or not fact.text.strip() or not fact.text.isprintable() or len(fact.text) > 900
                or type(fact.observed) is not int or not 0 < fact.observed <= now
                or type(fact.lifetime) is not int or not 1 <= fact.lifetime <= 604800
                or type(fact.share) is not bool or type(fact.priority) is not int or not 0 <= fact.priority <= 100):
            raise ValueError("Invalid context observation.")
        with self.connect() as db:
            # Receipts can accumulate while the optional publisher is offline.
            db.execute("DELETE FROM observation WHERE observed+lifetime<=?", (now,))
            if fact.expires <= now:
                return
            db.execute("""INSERT INTO observation VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(source, key, audience) DO UPDATE SET text=excluded.text, observed=excluded.observed,
                lifetime=excluded.lifetime, priority=excluded.priority, share=excluded.share
                WHERE excluded.observed >= observation.observed""",
                       (fact.source, fact.key, fact.text, fact.observed, fact.lifetime,
                        fact.priority, fact.share, fact.audience))

    def claim(self, destination, audience, allowed, now):
        with self.connect() as db:
            row = db.execute("SELECT version, pending, slots FROM publication WHERE destination=?",
                             (destination,)).fetchone()
            version, pending, saved = row or (0, 0, "{}")
            if pending:
                raise RuntimeError(f"Unconfirmed report {pending}. Check the App before resolving.")
            db.execute("DELETE FROM observation WHERE observed+lifetime<=?", (now,))
            rows = db.execute("SELECT * FROM observation WHERE share=1 AND audience IN ('', ?)"
                              " AND observed<=? ORDER BY priority DESC, observed DESC, source, key", (audience, now))
            facts = [Observation(*row) for row in rows if row[0] in allowed]
            previous = json.loads(saved)
            slots = make_reports(facts, previous, now)
            changes = []
            for key in sorted(previous.keys() | slots.keys()):
                new = slots.get(key, {})
                old = previous.get(key, {})
                if new and new.get("text") == old.get("text") and new.get("until") == old.get("until"):
                    continue
                changes.append({"key": key, "text": new.get("text", ""), "until": new.get("until", 0)})
            if not changes:
                return None
            version = max(version + 1, now * 1000)
            db.execute("INSERT OR REPLACE INTO publication VALUES (?, ?, ?, ?)",
                       (destination, version, version, saved))
            return version, changes, slots

    def finish(self, destination, version, slots):
        with self.connect() as db:
            changed = db.execute("UPDATE publication SET pending=0, slots=?"
                                 " WHERE destination=? AND pending>0 AND pending=?",
                                 (json.dumps(slots), destination, version)).rowcount
            if not changed:
                raise ValueError("Report claim changed.")


def make_reports(facts, previous, now):
    """Keep earlier placement where possible, with priority taking precedence."""
    keys = [f"harness_report_{n:02}" for n in range(1, 7)]
    preferred = {tuple(member): key for key, slot in previous.items() for member in slot["members"]}
    slots = {}
    for fact in facts:
        identity = (fact.source, fact.key, fact.audience)
        if fact.expires <= now + 30:
            continue
        for key in sorted(keys, key=lambda k: k != preferred.get(identity)):
            old = slots.get(key, {})
            text = old.get("text", "Voice Harness observations (UTC)") + "\n" + fact.line()
            if len(text.encode("utf-16-le")) > 2000:
                continue
            slots[key] = {"text": text, "members": [*old.get("members", []), identity],
                          "until": min(old.get("until", now + 86400), fact.expires)}
            break
    for key, slot in slots.items():
        old = previous.get(key, {})
        if old.get("text") == slot["text"] and now + 3600 < old["until"] < slot["until"]:
            slot["until"] = old["until"]
    return slots
