import { button, field, status } from "./operator_forms.js";
import { element, setText } from "./view.js";

const stamp = seconds => seconds ? new Date(seconds * 1000).toLocaleString() : "No record yet";
const sourceName = name => name === "operator.manual" ? "Manual notes" : name;
function remaining(seconds) {
  if (seconds <= 0) return "Expired";
  const minutes = Math.ceil(seconds / 60);
  return minutes < 60 ? minutes + " min left" : Math.floor(minutes / 60) + "h " + minutes % 60 + "m left";
}

export function kinTellPanel(request) {
  return {
    title: "Kin Tell", icon: "≋", singleton: true, minSize: { width: 325, height: 285 },
    mount(root) {
      const life = new AbortController();
      const panel = element("section", "view-body kin-tell");
      const toolbar = element("div", "task-toolbar");
      const summary = element("strong", "kin-summary", "Hannah");
      toolbar.append(summary);
      const refresh = button(toolbar, "Refresh", () => load());
      const sync = button(toolbar, "Sync now", () => load({ action: "sync" }), true);
      const tabs = element("div", "kin-tabs");
      const content = element("div", "kin-content");
      const dialog = element("dialog", "operator-dialog task-dialog");
      panel.append(toolbar, tabs);
      const feedback = status(panel);
      panel.append(content, dialog);
      root.append(panel);
      let state, busy = false, tab = "Observations", readAt, error = false;
      const now = () => state.now + Math.floor((Date.now() - readAt) / 1000);
      const describe = (name, value) => {
        const row = element("div", "kin-row");
        row.append(element("span", "muted", name), element("strong", "", value));
        content.append(row);
      };
      for (const name of ["Observations", "Reports", "Sources", "Delivery"]) {
        button(tabs, name, () => { tab = name; render(); content.scrollTop = 0; });
      }
      function controls() {
        refresh.disabled = busy;
        sync.disabled = busy || !state || error || !!state.pending;
        content.inert = busy || error;
        dialog.querySelectorAll("button").forEach(control => { control.disabled = busy; });
      }
      async function load(data = { action: "read" }, formStatus = null, auto = false) {
        if (busy || life.signal.aborted) return;
        busy = true;
        controls();
        const message = formStatus ?? feedback;
        if (!auto) setText(message, data.action === "read" ? "Loading observations…" :
          data.action === "sync" ? "Sending changed slots…" : "Saving changes…");
        try {
          const result = await request("/api/kin-tell", {
            scope: state?.scope, offset: state?.offset ?? 0, ...data,
          }, false, life.signal);
          if (life.signal.aborted) return;
          state = result;
          readAt = Date.now();
          error = false;
          if (formStatus) dialog.close();
          setText(feedback, result.pending ? "Delivery " + result.pending + " unconfirmed. Check Delivery before sending again." :
            result.synced !== undefined ? (result.synced ? "Updated " + result.synced + " of 6 slots." : "Already up to date.") :
            data.action === "read" ? "" : "Saved. Changes take effect at the next sync.");
          render();
        } catch (problem) {
          if (!life.signal.aborted) {
            if (!formStatus) error = true;
            setText(message, problem.message || "Refresh to check the outcome before repeating.");
          }
        } finally {
          busy = false;
          controls();
        }
      }

      function edit(item, remove = false) {
        const form = element("form", "task-form");
        const title = remove ? "Delete observation" : item ? "Edit observation" : "Add observation";
        dialog.setAttribute("aria-label", title);
        form.append(element("h3", "", title));
        const id = crypto.randomUUID().replaceAll("-", "");
        let text, lifetime, priority, share;
        if (remove) {
          form.append(element("p", "kin-text", item.text),
            element("span", "muted", "Removes the observation from the next report. The original task or alarm stays unchanged."));
        } else {
          text = field(form, "Observation", "textarea", { required: true, maxLength: 900, rows: 4, value: item?.text ?? "" });
          const count = element("span", "muted");
          const update = () => setText(count, text.value.length + " / 900 · One line");
          text.addEventListener("input", update);
          update();
          form.append(count);
          lifetime = field(form, item ? "Minutes from now (0 keeps current expiry)" : "Lifetime in minutes", "number",
            { min: item ? 0 : 1, max: 10080, required: true, value: item ? 0 : 60 });
          priority = field(form, "Priority (0–100, highest first)", "number",
            { min: 0, max: 100, required: true, value: item?.priority ?? 50 });
          share = field(form, "Share with Hannah when this source is enabled", "checkbox",
            { checked: item?.share ?? false, disabled: !!item && !item.manual });
          if (item && !item.manual) form.append(element("span", "muted",
            "The producer controls sharing and may replace this entry on its next update."));
        }
        if (item?.global) form.append(element("strong", "", "This observation is shared across destinations."));
        const note = status(form);
        const actions = element("div", "task-actions");
        button(actions, "Cancel", () => dialog.close());
        const save = button(actions, remove ? "Delete" : "Save", () => {}, true);
        save.type = "submit";
        form.append(actions);
        form.addEventListener("submit", event => {
          event.preventDefault();
          if (remove) return void load({ action: "delete", revision: item.revision }, note);
          if (!text.value.trim() || /[\r\n]/.test(text.value.trim())) {
            setText(note, "Enter a single line of text.");
            return;
          }
          void load({ action: item ? "edit" : "add", id, revision: item?.revision, text: text.value.trim(),
            priority: priority.valueAsNumber, lifetime: lifetime.valueAsNumber * 60, share: share.checked }, note);
        });
        dialog.replaceChildren(form);
        dialog.showModal();
        text?.focus();
      }
      dialog.addEventListener("cancel", event => { if (busy) event.preventDefault(); });

      function observations() {
        const header = element("div", "task-toolbar");
        header.append(element("strong", "kin-summary", state.total + " active"));
        button(header, "Add observation", () => edit(), true);
        content.append(header);
        if (!state.total) content.append(element("p", "muted",
          "No active observations. Add a note or use a Hannah tool to record a receipt."));
        for (const item of state.observations) {
          const row = element("article", "kin-observation");
          const label = element("div", "kin-row");
          const enabled = state.sources.some(s => s.name === item.source && s.enabled);
          const badge = !item.share ? "Private" : !enabled ? "Source off" : item.slot ? "Slot " + item.slot : "Excluded";
          label.append(element("strong", "", sourceName(item.source)), element("span", "kin-chip", badge));
          const footer = element("div", "task-toolbar");
          const expiry = element("span", "muted kin-summary");
          expiry.dataset.expires = item.expires;
          expiry.title = "Expires " + stamp(item.expires);
          footer.append(element("span", "muted", "Priority " + item.priority + " ·"), expiry);
          button(footer, "Edit", () => edit(item));
          button(footer, "Delete", () => edit(item, true));
          row.append(label, element("p", "kin-text", item.text), footer);
          content.append(row);
        }
        if (state.total > 100) {
          const pager = element("div", "task-toolbar");
          button(pager, "Previous", () => load({ action: "read", offset: state.offset - 100 })).disabled = !state.offset;
          pager.append(element("span", "", (state.offset + 1) + "–" + (state.offset + state.observations.length)));
          button(pager, "Next", () => load({ action: "read", offset: state.offset + 100 })).disabled = state.offset + 100 >= state.total;
          content.append(pager);
        }
      }

      function reports(open) {
        for (const [index, slot] of state.reports.entries()) {
          const card = element("details", "kin-slot");
          card.dataset.key = slot.key;
          card.open = open.has(slot.key);
          const label = element("summary");
          label.append(element("strong", "", "Slot " + (index + 1)),
            element("span", "muted", " · " + (slot.next?.size ?? 0) + " / 1,000"),
            element("span", "kin-chip", slot.changed ? (slot.next ? "Changed" : "Clear") :
              slot.next ? "Synced" : "Empty"));
          card.append(label);
          for (const [heading, value] of [["Next sync", slot.next], ["Last acknowledged", slot.sent]]) {
            card.append(element("h4", "", heading));
            if (value) {
              card.append(element("pre", "kin-text", value.text), element("span", "muted",
                value.count + " observations · " + remaining(value.until - now()) + " · " + stamp(value.until)));
            } else card.append(element("span", "muted", "Empty"));
          }
          content.append(card);
        }
      }
      function render() {
        for (const control of tabs.children) control.setAttribute("aria-pressed", String(control.textContent === tab));
        if (!state) return;
        const open = new Set([...content.querySelectorAll("details[open]")].map(node => node.dataset.key));
        const scroll = content.scrollTop;
        content.replaceChildren();
        setText(summary, state.host + " · " + (state.pending ? "Unconfirmed" :
          state.changes === 1 ? "1 changed slot" : state.changes + " changed slots"));
        if (tab === "Observations") observations();
        if (tab === "Reports") reports(open);
        if (tab === "Sources") {
          content.append(element("p", "muted", "Pausing a source removes its observations at the next sync. Tool permissions stay unchanged."));
          for (const source of state.sources) {
            const row = element("div", "kin-row");
            const box = field(row, sourceName(source.name), "checkbox", { checked: source.enabled });
            box.addEventListener("change", () => {
              const enabled = box.checked;
              box.checked = source.enabled;
              void load({ action: "source", source: source.name, enabled });
            });
            content.append(row);
          }
        }
        if (tab === "Delivery") {
          describe("Report owner", state.host);
          describe("Last check", stamp(state.checked));
          describe("Last acknowledgment", stamp(state.acknowledged));
          describe("Changed slots", state.changes + " / 6");
          describe("Unconfirmed version", state.pending || "None");
          const stale = state.checked && now() - state.checked > 660;
          content.append(element("p", "muted", state.pending ?
            "Check the Hannah Reports App. If delivery remains unconfirmed, reconcile this version on the host. Further sends are blocked." :
            stale ? "No check in over 11 minutes. Check the report watcher on " + state.host + "." :
            "The watcher checks every five minutes. An acknowledgment confirms App receipt only. Hannah may use the context on a later turn."));
        }
        tick();
        content.scrollTop = scroll;
      }
      function tick() {
        for (const node of content.querySelectorAll("[data-expires]")) setText(node, remaining(Number(node.dataset.expires) - now()));
      }
      render();
      void load();
      const clock = setInterval(tick, 15000);
      const timer = setInterval(() => {
        if (panel.getClientRects().length && !document.hidden && !dialog.open && !error &&
            !content.contains(document.activeElement)) void load({ action: "read" }, null, true);
      }, 60000);
      return () => { life.abort(); clearInterval(clock); clearInterval(timer); dialog.close(); };
    },
  };
}
