"""Locally granted actions for live Hannah turns. No model-selected endpoints."""

from contextlib import closing
from datetime import datetime
from hashlib import sha256
from http.client import HTTPConnection, HTTPException, HTTPSConnection
import json
import re
import sqlite3
import time
from urllib.parse import urlsplit
from uuid import uuid4

from .contracts import VoiceError
from .context_reports import ContextStore, Observation
from .hannah_tasks import HannahTasks, IDENTIFIER, task_due, task_text
from .hannah_tasks_http import TOKEN


TASKS = "hannah-tasks"
ALARMS = "hannah-alarms"
# The provider can supply only these fields. Request IDs and routing are local.
ACTIONS = {
    "hannah-tasks.add_task": ("add", {"title", "details", "due", "inMinutes"}),
    "hannah-tasks.find_tasks": ("find", {"query"}),
    "hannah-tasks.update_task": ("update", {"id", "title", "details", "due", "inMinutes", "done"}),
    "hannah-alarms.set_alarm": ("set", {"at", "inMinutes", "label"}),
    "hannah-alarms.edit_alarm": ("edit", {"id", "at", "inMinutes", "label"}),
    "hannah-alarms.delete_alarm": ("delete", {"id"}),
    "hannah-alarms.list_alarms": ("list", set()),
}
ALARM_ID = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")


def payload(intent, request):
    action, allowed = ACTIONS[intent.name]
    data = intent.arguments
    alarm = intent.name.startswith(ALARMS + ".")
    if data.keys() - allowed or any(type(v) not in (str, bool, int) for v in data.values()):
        raise ValueError
    if action in ("update", "edit", "delete"):
        if not (ALARM_ID if alarm else IDENTIFIER).fullmatch(data.get("id", "")):
            raise ValueError
        if action != "delete" and len(data) < 2:
            raise ValueError
    if action == "add" or "title" in data:
        task_text(data.get("title"), "title", 160, required=True)
    for field, limit in (("details", 2000), ("query", 160), ("label", 80)):
        if field in data:
            task_text(data[field], field, limit)
    if "done" in data and type(data["done"]) is not bool:
        raise ValueError
    if "due" in data:
        task_due(data["due"])
    if "inMinutes" in data:
        delay = data["inMinutes"]
        if (type(delay) is not int or not (5 if alarm else 1) <= delay <= 525600
                or "due" in data or "at" in data):
            raise ValueError
    if "at" in data:
        if not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d(?::\d\d)?(?:Z|[+-]\d\d:\d\d)", data["at"]):
            raise ValueError
        datetime.fromisoformat(data["at"])
    if action == "set" and not ("at" in data or "inMinutes" in data):
        raise ValueError
    return {"action": action, **data, **({"requestId": request} if alarm or action == "add" else {})}


def service(origin, token):
    url = urlsplit(origin)
    host = url.hostname or ""
    if (not TOKEN.fullmatch(token) or not url.port or origin != f"{url.scheme}://{host}:{url.port}"
            or url.path or url.query or url.fragment):
        raise ValueError
    if url.scheme == "http" and host == "127.0.0.1":
        return HTTPConnection(host, url.port, timeout=14)
    if url.scheme == "https" and re.fullmatch(r"[a-z0-9-]+(?:\.[a-z0-9-]+)+\.ts\.net", host):
        return HTTPSConnection(host, url.port, timeout=14)
    raise ValueError


def post(connection, token, group, data):
    with closing(connection):
        connection.request("POST", "/v1/" + group, json.dumps(data, ensure_ascii=False).encode(),
                           {"Authorization": "Bearer " + token, "Content-Type": "application/json"})
        response = connection.getresponse()
        if response.status in (400, 401, 403, 404, 409):
            raise VoiceError("Service refused request.")
        if response.status != 200:
            raise ValueError
        body = response.read(65_537)
        if len(body) > 65_536:
            raise ValueError
        return json.loads(body)


def prepare(settings, destination, intent, request):
    config = json.loads((settings.local / "hannah-tools.json").read_text("utf-8-sig"))
    enabled = config["actions"]
    if (not isinstance(enabled, list) or not set(enabled) <= ACTIONS.keys() or intent.name not in enabled
            or not re.fullmatch(r"[A-Z_][A-Z0-9_]{0,79}", config["kin"])):
        raise ValueError
    kin = settings.reply_key(config["kin"])
    if not kin or destination != "kindroid:" + sha256(kin.encode()).hexdigest():
        raise ValueError
    group = intent.name.split(".")[0]
    origin = config[group]
    data = payload(intent, request)
    share = config.get("report_actions", [])
    if not isinstance(share, list) or not set(share) <= set(enabled):
        raise ValueError
    if group == TASKS and origin == "local":
        if (settings.local / "hannah-tasks-remote.json").exists():
            raise ValueError
        return (lambda: HannahTasks(settings.local).change(data, source="Hannah")), intent.name in share
    token = settings.reply_key("HANNAH_TASKS_TOKEN" if group == TASKS else "HANNAH_ALARMS_TOKEN")
    connection = service(origin, token)
    return (lambda: post(connection, token, group, data)), intent.name in share


def task_line(row):
    if not IDENTIFIER.fullmatch(row["id"]) or not isinstance(row["title"], str):
        raise ValueError
    due = " · due " + row["due"] if row["due"] else ""
    return f"{row['title']}{due} · ID {row['id']}"


def alarm_line(row):
    if not ALARM_ID.fullmatch(row["id"]):
        raise ValueError
    when = row.get("displayAt") or datetime.fromtimestamp(row["at"] / 1000).astimezone().isoformat()
    return f"{when} {row.get('label', '')} · ID {row['id']}"


def receipt(intent, request, result):
    action = ACTIONS[intent.name][0]
    if action == "find":
        items = [task_line(row) for row in result["tasks"]]
        text = "\n".join(items) or "No matches."
        return "applied", "Open tasks\n" + text + ("\nMore matches available." if result["more"] else "")
    if action in ("add", "update"):
        task = result["task"]
        if action == "update" and task["id"] != intent.arguments["id"]:
            raise ValueError
        return "applied", ("Completed task · " if task["done"] else "Saved task · ") + task_line(task)
    if result["requestId"] != request:
        raise ValueError
    state = result["state"]
    if state == "queued":
        return "queued", f"Alarm queued. Phone confirmation pending. Check before repeating. Request {request}."
    if state in ("rejected", "expired", "unavailable"):
        return state, f"Phone alarm request {state}."
    if state != "applied":
        raise ValueError
    if action == "list":
        items = [alarm_line(row) for row in result["alarms"]]
        return "applied", "Phone alarms\n" + ("\n".join(items) or "No scheduled alarms.")
    if action == "delete":
        return "applied", "Phone confirmed alarm deletion · " + intent.arguments["id"]
    if action == "edit" and result["alarm"]["id"] != intent.arguments["id"]:
        raise ValueError
    return "applied", "Phone confirmed alarm · " + alarm_line(result["alarm"])


def report_receipt(directory, destination, program, request, body):
    observed = int(time.time())
    store = ContextStore(directory)
    for index, line in enumerate(body.splitlines()[:20]):
        text = " ".join(line.split())
        if text:
            store.observe(Observation(program, f"{request}.{index:02}", f"{program} · {text}"[:900],
                                      observed, 1800, priority=80, share=True, audience=destination))


def run_tool(store, settings, turn, destination, intent, stop, stage):
    program = intent.name if intent.name in ACTIONS else "Unknown or malformed action"
    ident = uuid4()
    request = str(ident) if program.startswith(ALARMS + ".") else ident.hex
    if stop.is_set() or not store.claim_tool(turn, destination, request, program):
        return None
    try:
        execute, share = prepare(settings, destination, intent, request)
    except (OSError, KeyError, TypeError, ValueError, VoiceError, AttributeError, RecursionError):
        return store.finish_tool(turn, "blocked", f"{program} · No local action. Check input and local grants.")
    stage(f"Running {program}")
    if stop.is_set():
        return store.finish_tool(turn, "cancelled", f"{program} cancelled before dispatch.")
    try:
        outcome, body = receipt(intent, request, execute())
        body.encode()
    except VoiceError:
        outcome, body = "rejected", f"{program} rejected. Check inputs and service access."
    except (OSError, HTTPException, sqlite3.Error, KeyError, TypeError, ValueError, AttributeError,
            OverflowError, RecursionError):
        outcome, body = "uncertain", f"{program} unconfirmed. Check before repeating. Request {request}."
    if share:
        try:
            report_receipt(settings.local, destination, program, request, body)
        except (sqlite3.Error, OSError, ValueError):
            body += "\nCould not save this receipt for context reporting."
    notice = store.finish_tool(turn, outcome, body)
    stage(f"{program} · {outcome}")
    return notice
