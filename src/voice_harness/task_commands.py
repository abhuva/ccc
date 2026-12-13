"""Task commands shared by local clients without an HTTP dependency."""

import sqlite3

from .contracts import VoiceError
from .task_documents import publish_documents
from .task_prompts import prompt_path
from .task_store import ident


def task_command(store, documents, data):
    if not isinstance(data, dict):
        raise ValueError
    store.prepare()
    action = data.get("action")
    if action == "open-inbox":
        return documents.open_managed(store.directory, ("inbox.md",))
    if action == "detail":
        return store.detail(data.get("id"))
    if action == "prompt-list":
        return store.prompt_choices()
    if action == "open-prompt":
        path = prompt_path(store.prompts, data.get("name"))
        return documents.open_managed(store.prompts, (path.name,))
    if action == "activate-prompt":
        return store.activate_prompt(data.get("name"), data.get("revision"))
    if action == "open-task":
        path = publish_documents(store, ident(data.get("id")))
        return documents.open_managed(store.directory, ("documents", path.name))
    if action == "process-inbox":
        result = store.process_inbox()
    else:
        result = store.change(data)
    try:
        publish_documents(store)
    except (OSError, sqlite3.Error, VoiceError):
        result["warning"] = " ".join(filter(None, (result.get("warning"),
            "Work was saved. Markdown documents will refresh when opened.")))
    return result
