"""Bounded transcript pages shared by operator clients."""

from dataclasses import asdict

from .contracts import VoiceError
from .display_text import bounded_text, json_text_size


def session_page(app, ident=None, before=None):
    if before is not None and (type(before) is not int or not 0 < abs(before) < 2**63):
        raise ValueError
    current = app.sessions.get(ident)
    limit = 50
    while True:
        rows, previous, reply_id, has_reply = app.sessions.transcript_page(current.id, limit=limit, before=before)
        if sum(json_text_size(row.body) + json_text_size(row.tool_call) for row in rows) <= 1024 * 1024 or limit == 1:
            break
        limit = max(1, limit // 2)
    messages = [asdict(row) for row in rows]
    if limit == 1:
        for row in messages:
            row["body"] = bounded_text(row["body"], 512 * 1024)
    if before is None and app.controls().busy:
        indices = {row["id"]: index for index, row in enumerate(messages)}
        for ident, message in app.session_live.copy().values():
            if ident == current.id:
                row = asdict(message)
                row["body"] = bounded_text(row["body"], 128 * 1024)
                index = indices.get(message.id)
                if index is None:
                    messages.append(row)
                else:
                    messages[index] = row
    return {"id": current.id, "messages": messages, "before": previous, "has_reply": has_reply}, reply_id


def phone_session_view(app, ident, before):
    session = app.sessions.get(ident)
    controls = app.controls(phone=True)
    operation = app.operation_status if app.operation_session == session.id else {}
    page, reply_id = session_page(app, session.id, before)
    return {
        "page": page, "revision": app.session_revision(session),
        "label": session.config.label,
        "busy": controls.busy,
        "can_call": controls.can_call,
        "can_send": app._idle() and not controls.error and
                    (session.config.model.provider == "local" or not controls.delivery_review),
        "delivery_review": controls.delivery_review,
        "error": controls.error,
        "job": operation.get("id"),
        "reply_id": reply_id,
        "stage": operation.get("stage", ""),
    }


def operator_session(app):
    current = app.sessions.get()
    return {"id": current.id, "title": current.title, "label": current.config.label,
            "revision": app.session_revision(current),
            "provider": current.config.model.provider, "model_id": current.config.model_id,
            "prompt_id": current.config.prompt_id, "page": app.transcript_page(current.id),
            "operation": app.operation_status, "controls": asdict(app.controls()),
            "startup_error": app.startup_error, "mic": app.mic_levels, "speaker": app.speaker_levels}


def operator_catalog_page(app, kind, offset, revision):
    if type(offset) is not int or not 0 <= offset < 2**31:
        raise ValueError
    limit = 32
    if revision != app.catalog_revision:
        raise VoiceError("The session catalog changed. Reload its entries.")
    if kind == "sessions":
        items = app.sessions.summaries(limit=limit + 1, offset=offset)
    elif kind in ("models", "prompts"):
        read = app.sessions.models if kind == "models" else app.sessions.prompts
        items = [(ident, asdict(profile)) for ident, profile in read(limit=limit + 1, offset=offset).items()]
    else:
        raise ValueError
    return {"items": items[:limit], "next": offset + limit if len(items) > limit else None}
