"""Local inventory, explicit remote reconciliation and Code Graph retention."""

import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3
from time import time
from uuid import uuid4

from .contracts import VoiceError
from .private_storage import _check_path, protect_directory


def storage_root(directory):
    if directory.exists():
        _check_path(directory, directory=True)
    return directory.resolve()


def database(path, *, write=False):
    if path.resolve() != path:
        raise VoiceError("Use a regular local storage path.")
    _check_path(path)
    mode = "rw" if write else "ro"
    return closing(sqlite3.connect(path.as_uri() + "?mode=" + mode, uri=True, timeout=2))


def inventory(directory):
    """Report metadata only. Never open a host State or run its crash recovery."""
    directory = storage_root(directory)
    groups = {
        "sessions": ("sessions.sqlite3*",),
        "work": ("state.sqlite3*",),
        "artifacts": ("artifacts/*.data",),
        "tasks": ("tasks/tasks.sqlite3*", "tasks/documents/*.md", "tasks/prompts/*.md"),
        "inbox": ("tasks/inbox.md", "tasks/inbox-archive/*.md"),
        "graph": ("code-graph/index.sqlite3*",),
        "graph archives": ("code-graph/archives/*.sqlite3",),
        "notebooks": ("supernote/inbox.sqlite3*",),
        "ocr": ("ocr/*/*",),
    }
    result = {}
    for group, patterns in groups.items():
        sizes = []
        for pattern in patterns:
            for file in directory.glob(pattern):
                if file.resolve() != file or not file.is_file():
                    continue
                info = file.stat()
                sizes.append((info.st_size, info.st_mtime))
        result[group] = {"files": len(sizes), "bytes": sum(item[0] for item in sizes),
                         "oldestModified": min((item[1] for item in sizes), default=None)}
    state = directory / "state.sqlite3"
    if state.exists():
        with database(state) as db:
            result["artifactReferences"] = db.execute("""
                SELECT count(*) FROM (
                    SELECT result_version FROM work WHERE result_version IS NOT NULL
                    UNION SELECT json_extract(g.value, '$.ref.version')
                    FROM work w, json_each(w.request,'$.grants') g
                )""").fetchone()[0]
            if db.execute("SELECT 1 FROM sqlite_master WHERE name='dispatch'").fetchone():
                result["unconfirmedStops"] = [
                    dict(zip(("child", "parent", "node", "capability", "deadline"), row))
                    for row in db.execute("SELECT child,parent,node,capability,deadline FROM dispatch "
                                          "WHERE state='stop unconfirmed' ORDER BY rowid")]
    graph = directory / "code-graph" / "index.sqlite3"
    if graph.exists():
        with database(graph) as db:
            result["graph"]["snapshots"] = db.execute("SELECT count(*) FROM snapshot").fetchone()[0]
    return result


def checked_stop(directory, node, child):
    with database(storage_root(directory) / "state.sqlite3", write=True) as db, db:
        changed = db.execute("UPDATE dispatch SET state='operator checked' "
                             "WHERE node=? AND child=? AND state='stop unconfirmed'", (node, child))
        if changed.rowcount != 1:
            raise VoiceError("No matching unconfirmed stop. Check the node and ticket.")


def archive_graph(directory, keep):
    """Retain a complete private SQLite backup before compacting rebuildable data."""
    if keep < 1:
        raise VoiceError("Retain at least one graph snapshot.")
    root = storage_root(directory) / "code-graph"
    path = root / "index.sqlite3"
    with database(path, write=True) as db, db:
        db.execute("BEGIN IMMEDIATE")
        count = db.execute("SELECT count(*) FROM snapshot").fetchone()[0]
        if count <= keep:
            return
        archives = root / "archives"
        protect_directory(archives, archives.glob("*.sqlite3"))
        archive = archives / f"{int(time())}-{uuid4().hex}.sqlite3"
        archive.touch(mode=0o600, exist_ok=False)
        with database(path) as source, database(archive, write=True) as target:
            source.backup(target)
            if target.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
                raise VoiceError("Could not verify the archive. All original snapshots were retained.")
        db.execute("DELETE FROM snapshot WHERE rowid NOT IN "
                   "(SELECT rowid FROM snapshot ORDER BY created DESC, rowid DESC LIMIT ?)", (keep,))
        db.execute("DELETE FROM parse")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--checked-stop", nargs=2, metavar=("NODE", "CHILD"))
    action.add_argument("--archive-graph-keep", type=int, metavar="N")
    args = parser.parse_args()
    directory = args.root.resolve() / "var"
    try:
        if args.checked_stop:
            checked_stop(directory, *args.checked_stop)
        if args.archive_graph_keep is not None:
            archive_graph(directory, args.archive_graph_keep)
        print(json.dumps(inventory(directory), indent=2))
    except (OSError, sqlite3.Error, VoiceError) as exc:
        parser.error(str(exc) if isinstance(exc, VoiceError) else "Cannot verify local storage. Check permissions and version.")


if __name__ == "__main__":
    main()
