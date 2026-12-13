"""Operator commands on the report owner's machine. Never return pairing material."""

from dataclasses import astuple
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3
import sys
import time

from .context_reports import ContextStore, MANUAL, Observation, SLOT_KEYS, plan
from .kindroid_reports import publish, report_scope


class Conflict(Exception):
    pass


def revision(fact):
    return sha256(json.dumps(astuple(fact)).encode()).hexdigest()


def describe(slot):
    if not slot.get("text"):
        return None
    return {"text": slot["text"], "until": slot["until"], "count": len(slot["members"]),
            "size": len(slot["text"].encode("utf-16-le")) // 2}


def snapshot(store, db, destination, audience, allowed, now, offset):
    facts = store.active(db, audience, now)
    paused = store.paused(db, audience)
    _, pending, saved = store.publication(db, destination)
    previous = json.loads(saved)
    slots, changes = plan(facts, previous, now, allowed - paused, audience)
    checked, ack = db.execute("SELECT checked, acknowledged FROM report_activity WHERE destination=?",
                              (destination,)).fetchone() or (None, None)
    changed = {item["key"] for item in changes}
    members = {tuple(member): i for i, key in enumerate(SLOT_KEYS, 1)
               for member in slots.get(key, {}).get("members", [])}
    offset = min(offset, max(0, (len(facts) - 1) // 100 * 100))
    return {
        "scope": destination, "checked": checked, "acknowledged": ack, "pending": pending,
        "changes": len(changes), "total": len(facts), "offset": offset, "now": now,
        "sources": [{"name": source, "enabled": source not in paused} for source in sorted(allowed)],
        "observations": [
            {"revision": revision(f), "text": f.text, "source": f.source, "priority": f.priority,
             "observed": f.observed, "expires": f.expires, "share": bool(f.share),
             "slot": members.get((f.source, f.key, f.audience)), "manual": f.source == MANUAL,
             "global": not f.audience}
            for f in facts[offset:offset + 100]
        ],
        "reports": [{"key": key, "changed": key in changed, "next": describe(slots.get(key, {})),
                     "sent": describe(previous.get(key, {}))} for key in SLOT_KEYS],
    }


def change(store, db, audience, allowed, now, data):
    action = data["action"]
    if action == "source":
        source = data["source"]
        if source not in allowed or type(data["enabled"]) is not bool:
            raise ValueError
        if data["enabled"]:
            db.execute("DELETE FROM report_pause WHERE audience=? AND source=?", (audience, source))
        else:
            db.execute("INSERT OR IGNORE INTO report_pause VALUES (?,?)", (audience, source))
        return
    if action not in ("add", "edit", "delete"):
        raise ValueError
    old = None
    if action != "add":
        old = next((f for f in store.active(db, audience, now) if revision(f) == data["revision"]), None)
        if not old:
            raise Conflict("Observation changed or expired. Refresh before editing.")
        if action == "delete":
            db.execute("DELETE FROM observation WHERE source=? AND key=? AND audience=?",
                       (old.source, old.key, old.audience))
            return
    elif not re.fullmatch("[a-f0-9]{32}", data["id"]):
        raise ValueError
    text, lifetime, share = data["text"], data["lifetime"], data["share"]
    if not isinstance(text, str) or type(lifetime) is not int or type(share) is not bool:
        raise ValueError
    if old and old.source != MANUAL and share != bool(old.share):
        raise ValueError
    keep = old and lifetime == 0
    fact = Observation(old.source if old else MANUAL, old.key if old else data["id"],
                       text.strip(), old.observed if keep else now, old.lifetime if keep else lifetime,
                       data["priority"], share, old.audience if old else audience)
    store.validate(fact, now)
    if old:
        db.execute("UPDATE observation SET text=?, observed=?, lifetime=?, priority=?, share=?"
                   " WHERE source=? AND key=? AND audience=?",
                   (fact.text, fact.observed, fact.lifetime, fact.priority, fact.share,
                    fact.source, fact.key, fact.audience))
    elif not db.execute("INSERT OR IGNORE INTO observation VALUES (?,?,?,?,?,?,?,?)", astuple(fact)).rowcount:
        raise Conflict("Observation already exists. Refresh to check it.")


def process(directory, data):
    try:
        destination, audience, allowed = report_scope(directory)
    except (OSError, KeyError, ValueError, TypeError, AttributeError):
        return {"error": "Kin Tell needs a paired, enabled report receiver on this host."}
    if not isinstance(data, dict):
        raise ValueError
    action, offset = data["action"], data.get("offset", 0)
    if type(offset) is not int or offset < 0 or offset % 100:
        raise ValueError
    if action != "read" and data.get("scope") != destination:
        raise Conflict("Report destination changed. Refresh first.")
    store = ContextStore(directory)
    synced = None
    if action == "sync":
        try:
            synced = publish(directory, expected=destination)
        except RuntimeError:
            # Show the durable pending version. No retry on an uncertain delivery.
            pass
    with store.connect() as db:
        now = int(time.time())
        if action not in ("read", "sync"):
            change(store, db, audience, allowed, now, data)
        result = snapshot(store, db, destination, audience, allowed, now, offset)
        if synced is not None:
            result["synced"] = synced
        return result


def execute(directory, data):
    try:
        return process(directory, data)
    except Conflict as exc:
        return {"error": str(exc)}
    except (KeyError, ValueError, TypeError, AttributeError, RecursionError, OverflowError):
        return {"error": "Check the observation, lifetime and priority, then refresh."}
    except (OSError, sqlite3.Error):
        return {"error": "Report store unavailable. Refresh to check the outcome before repeating."}


if __name__ == "__main__":
    print(json.dumps(execute(Path("var"), json.loads(sys.stdin.buffer.readline(65537)))))
