import { element, setText } from "./view.js";
import { action, button, offlineSummary, positionPopover, resizableComposer, status, transcript } from "./operator_forms.js";
import { renderMarkdown } from "./session_markdown.js";

const title = "Kindroid Hannah";

function toolPill(body, details) {
  const existing = body.parentElement.querySelector(".session-tool");
  if (existing) {
    if (details) setText(existing.nextElementSibling, details);
    else {
      existing.nextElementSibling.remove();
      existing.remove();
    }
    return;
  }
  if (!details) return;
  const pill = element("button", "session-tool", "tool-call");
  pill.type = "button";
  const preview = element("pre", "workspace-popover session-tool-preview", details);
  preview.id = "tool-" + crypto.randomUUID();
  preview.popover = "auto";
  preview.setAttribute("role", "tooltip");
  pill.setAttribute("aria-describedby", preview.id);
  let timer;
  function show() {
    clearTimeout(timer);
    if (!preview.matches(":popover-open")) preview.showPopover();
    positionPopover(preview, pill);
  }
  function leave(event) {
    if (event.pointerType === "touch") return;
    clearTimeout(timer);
    timer = setTimeout(() => {
      if (preview.matches(":popover-open") && !pill.matches(":focus-visible") &&
          !preview.matches(":hover, :focus-within")) preview.hidePopover();
    }, 160);
  }
  pill.addEventListener("pointerenter", event => { if (event.pointerType !== "touch") show(); });
  pill.addEventListener("focus", () => { if (pill.matches(":focus-visible")) show(); });
  pill.addEventListener("click", show);
  preview.addEventListener("pointerenter", () => clearTimeout(timer));
  for (const node of [pill, preview]) {
    node.addEventListener("pointerleave", leave);
    node.addEventListener("blur", leave);
  }
  body.before(pill, preview);
}

export const sessions = {
  title, icon: "▤", fullWidth: 315, fullHeight: 225, offline: true,
  indicator: (_snapshot, state) => state.operator?.session.controls.delivery_review ? "!" : "",
  compact(root, _snapshot, state) {
    const session = state.operator?.session;
    offlineSummary(root, title, state, [["Session", session?.title], ["Model", session?.label],
      ["Status", session?.operation.stage ?? "Idle"]]);
  },
  mount(root, store) {
    root.classList.add("sessions-view");
    const note = status(root);
    note.classList.add("feedback");
    const send = action(store, note);
    const profileLabel = status(root);
    const history = element("div", "operator-transcript session-transcript");
    history.setAttribute("aria-label", "Session transcript");
    history.tabIndex = 0;
    const paging = element("div", "voice-actions");
    const older = button(paging, "Older messages", async () => {
      const result = await send("session_page", { id: current.id, before: (page ?? current.page).before });
      if (result?.page && result.page.id === current?.id) {
        page = result.page;
        renderPage();
        history.scrollTop = 0;
      }
    });
    const latest = button(paging, "Latest messages", () => { page = null; renderPage(); });
    root.append(paging, history);
    const text = resizableComposer(root, "Type a message", "session-composer", { rows: 2 });
    const controls = element("div", "voice-actions");
    const receiptKey = "session-send";
    let pending = JSON.parse(sessionStorage.getItem(receiptKey) || "null");
    let draftRevision, submitting = false;
    if (pending) note.textContent = "An earlier submission needs checking. Retry the same message to recover it.";
    text.addEventListener("input", () => {
      if (!text.value) draftRevision = undefined;
      else draftRevision ??= current?.revision;
    });
    const submit = button(controls, "Send", async () => {
      const draft = text.value;
      if (!draft.trim() || submitting) return;
      const { id, revision, label } = current;
      submitting = true;
      try {
        const bytes = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(draft.trim()));
        const digest = Array.from(new Uint8Array(bytes)).join(".");
        if (draft !== text.value || current?.id !== id || current.revision !== revision) return;
        const retry = pending?.id === id && pending.digest === digest;
        if (pending && !retry &&
            !window.confirm("The previous send is unresolved. Have you checked it and want a new submission?")) return;
        const original = retry ? pending.revision : draftRevision;
        if (original && original !== revision &&
            !window.confirm("The destination changed. Authorize this draft for " + label + "?")) return;
        // A retry preserves the ID even after reauthorization. The host checks
        // for an existing receipt before allowing any new provider effect.
        const submission = retry ? pending.submission : crypto.randomUUID().replaceAll("-", "");
        pending = { id, revision, digest, submission };
        sessionStorage.setItem(receiptKey, JSON.stringify(pending));
        if (await send("session_send", { id, revision, text: draft, submission }) !== undefined) {
          sessionStorage.removeItem(receiptKey);
          pending = null;
          if (text.value === draft && current?.id === id) {
            text.value = "";
            draftRevision = undefined;
          }
          page = null;
          renderPage();
        }
      } catch {
        note.textContent = "Could not verify the submission. Check the conversation before trying again.";
      } finally {
        submitting = false;
      }
    }, true);
    const start = button(controls, "Call", () => send("session_call", { id: current.id, revision: current.revision }), true);
    const stop = button(controls, "Stop", () => send("session_stop", current.operation.id));
    const replay = button(controls, "Play last reply", () => send("session_play", current.id));
    const refresh = button(controls, "Refresh history", async () => {
      const id = current.id;
      if (await send("session_refresh_history", id) !== undefined && current?.id === id) {
        page = null;
        renderPage();
        history.scrollTop = history.scrollHeight;
      }
    });
    const review = button(controls, "I checked delivery", () => send("acknowledge_delivery", current.controls.delivery_id));
    root.append(controls);
    const operation = status(root);
    const delivery = status(root);
    let current, page, lastSession, lastProfile;
    for (const control of [text, submit, start, stop, replay, refresh, review, older, latest]) control.disabled = true;
    older.hidden = latest.hidden = review.hidden = refresh.hidden = true;

    function renderPage() {
      if (!current) return;
      const display = page ?? current.page;
      transcript(history, display.messages, JSON.stringify([display.id, page?.before, display.messages]), {
        outgoing: message => message.speaker === "Marc",
        renderBody: (target, body, message) => {
          toolPill(target, message.tool_call);
          target.hidden = !body;
          if (message.id.startsWith("kindroid-history-") || message.speaker === "System") setText(target, body);
          else renderMarkdown(target, body);
        },
      });
      older.hidden = display.before === null;
      latest.hidden = !page;
    }
    text.addEventListener("keydown", event => {
      if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
        event.preventDefault();
        submit.click();
      }
    });

    return (_snapshot, state) => {
      current = state.operator?.session;
      const enabled = !!(current && !state.operatorPending && !state.saving && !current.controls.busy);
      for (const input of [text, submit, start, replay, review, older, latest]) input.disabled = !enabled;
      stop.disabled = !current?.controls.can_stop || state.operatorPending;
      refresh.hidden = current?.provider !== "kindroid";
      refresh.disabled = !enabled;
      if (!current) {
        setText(profileLabel, "Start the harness to open sessions.");
        return;
      }
      const profile = JSON.stringify([current.model_id, current.prompt_id, current.label]);
      if (lastSession !== current.id) {
        if (lastSession !== undefined) { text.value = ""; draftRevision = undefined; }
        page = null;
      } else if (lastProfile !== profile) {
        page = null;
      }
      lastSession = current.id;
      lastProfile = profile;
      setText(profileLabel, [current.title, current.label,
        current.provider === "kindroid" ? "Existing Kindroid conversation" : ""].filter(Boolean).join(" · "));
      start.disabled = !enabled || !current.controls.can_call;
      replay.disabled = !enabled || !current.page.has_reply;
      review.hidden = !current.controls.delivery_review;
      setText(delivery, current.controls.delivery_review || current.controls.error);
      setText(operation, [current.operation.stage || current.startup_error, current.operation.route].filter(Boolean).join(" · "));
      latest.disabled = false;
      renderPage();
    };
  },
};
