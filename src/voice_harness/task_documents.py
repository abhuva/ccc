"""Publish readable Markdown for each task and subtask."""

from collections import defaultdict
import json
import os

from .local_file_updates import document_lock
from tempfile import NamedTemporaryFile

from .contracts import VoiceError
from .task_store import ident


def markdown(task, tasks, children, blocked):
    def links(keys):
        return "\n".join(f"- [{key[:8]}]({key}.md) {tasks[key]['title']} · {tasks[key]['state']}" for key in keys)

    key = task["id"]
    parts = [f"# {task['title']}", f"Task `{key}` · {task['kind']} · {task['state']}",
             f"Project: {task['project'] or 'Unassigned'} · Priority: {task['priority']}",
             "## Description", task["description"], "## Acceptance criteria", task["acceptance"]]
    if task["reason"]:
        parts += ["## Current status", task["reason"]]
    if task["parent"]:
        parts += ["## Parent", links([task["parent"]])]
    for name, keys in (("Subtasks", children[key]),
                       ("Dependencies", task["dependencies"]),
                       ("Blocks", blocked[key])):
        if keys:
            parts += [f"## {name}", links(keys)]
    if task["source"]:
        parts += ["## Original inbox note", task["source"]]
    if task["updates"]:
        parts += ["## Progress", *(f"### {note['at']} · {note['author']}\n\n{note['text']}"
                                    for note in task["updates"])]
    if task["results"]:
        parts += ["## Results", *(f"Git revision `{result['revision']}` · Job `{result['job']}`\n\n{result['summary']}"
                                  for result in task["results"])]
    return "\n\n".join(part for part in parts if part) + "\n"


def publish_documents(store, key=None):
    """Serialize projections alongside changes so an older job cannot replace newer notes."""
    with document_lock(store.directory / "publish"):
        with store.connect() as db:
            pending = dict(db.execute("SELECT id, token FROM document_pending"))
            if key is None and not pending:
                return None
            tasks = {item: {"id": item, "title": title, "state": state, "parent": parent,
                            "dependencies": json.loads(dependencies)}
                     for item, title, state, parent, dependencies in db.execute("""
                        SELECT id, json_extract(body,'$.title'), json_extract(body,'$.state'),
                               json_extract(body,'$.parent'), json_extract(body,'$.dependencies')
                        FROM task ORDER BY rowid""")}
            if key is not None and ident(key) not in tasks:
                raise VoiceError("This task no longer exists.")
            children, blocked = defaultdict(list), defaultdict(list)
            for item in tasks.values():
                children[item["parent"]].append(item["id"])
                for dependency in item["dependencies"]:
                    blocked[dependency].append(item["id"])
            targets = {key} if key else set(pending)
            if key is None:
                for changed in pending:
                    targets.update(children[changed])
                    targets.update(blocked[changed])
            rows = [json.loads(db.execute("SELECT body FROM task WHERE id=?", (item,)).fetchone()[0])
                    for item in targets if item in tasks]
        store.documents.mkdir(exist_ok=True)
        if store.documents.resolve() != store.documents:
            raise VoiceError("The task document directory must be local to the task store.")
        for task in rows:
            target = store.documents / f"{task['id']}.md"
            content = markdown(task, tasks, children, blocked).encode("utf-8")
            if not target.is_symlink() and target.is_file() and target.read_bytes() == content:
                continue
            temporary = None
            try:
                with NamedTemporaryFile(dir=store.documents, prefix=".task-", suffix=".tmp", delete=False) as file:
                    temporary = file.name
                    file.write(content)
                os.replace(temporary, target)
            finally:
                if temporary is not None and os.path.exists(temporary):
                    os.unlink(temporary)
        # A concurrent edit gets a different token and will be republished.
        if key is None:
            with store.connect(write=True) as db:
                db.executemany("DELETE FROM document_pending WHERE id=? AND token=?", pending.items())
    return store.documents / f"{key}.md" if key is not None else None
