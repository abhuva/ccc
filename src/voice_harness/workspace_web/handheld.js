export function bindHandheld(launchers, preferences, openPanel, report) {
  const panels = document.getElementById("handheld-panel");
  panels.append(new Option("Panels", ""));
  for (const [id, spec] of Object.entries(launchers)) panels.append(new Option(spec.title || id, id));
  panels.addEventListener("change", () => {
    if (panels.value) openPanel(panels.value);
    panels.value = "";
  });
  panels.hidden = false;

  const zoom = document.getElementById("handheld-zoom");
  zoom.value = String(preferences.state.handheldZoom ?? 100);
  zoom.disabled = !preferences.ready;
  zoom.hidden = false;
  zoom.addEventListener("change", async () => {
    zoom.disabled = true;
    if (!await preferences.change({ handheldZoom: Number(zoom.value) })) {
      zoom.value = String(preferences.state.handheldZoom ?? 100);
      report(preferences.error, true);
    }
    zoom.disabled = false;
  });
  bindKeyboard();
}

function bindKeyboard() {
  const toggle = document.getElementById("handheld-keyboard");
  const keyboard = document.getElementById("touch-keyboard");
  let field = null, shift = false, symbols = false;

  function editable(target) {
    return target.matches?.('textarea,input:not([type]),input:is([type="text"],[type="email"],'
      + '[type="url"],[type="search"],[type="password"],[type="tel"])') && !target.readOnly && !target.disabled;
  }

  function show(visible) {
    keyboard.hidden = !visible;
    document.body.classList.toggle("keyboard-open", visible);
    toggle.setAttribute("aria-expanded", String(visible));
    if (visible && field?.isConnected) {
      field.focus({ preventScroll: true });
      field.scrollIntoView({ block: "nearest" });
    }
  }

  function edit(value) {
    if (!field?.isConnected || !editable(field)) return;
    const end = field.selectionEnd ?? field.value.length;
    const start = field.selectionStart ?? end;
    const removing = value === "Backspace";
    const from = removing && start === end ? Math.max(0, start - 1) : start;
    const text = removing ? "" : value;
    if (text === "\n" && field.tagName !== "TEXTAREA") return show(false);
    field.focus({ preventScroll: true });
    if (field.selectionStart !== null) field.setRangeText(text, from, end, "end");
    else field.value = field.value.slice(0, from) + text + field.value.slice(end);
    field.dispatchEvent(new InputEvent("input", {
      bubbles: true, inputType: removing ? "deleteContentBackward" : "insertText", data: text,
    }));
    if (shift && !removing) { shift = false; render(); }
  }

  function render() {
    keyboard.replaceChildren();
    const rows = symbols ? ["1234567890", "@#$%&*-_+=", "!?/()€äöüß"] : ["qwertyuiop", "asdfghjkl", "zxcvbnm,."];
    for (const keys of rows) {
      const row = document.createElement("div");
      row.className = "keyboard-row";
      for (const key of keys) {
        const character = shift ? key === "ß" ? "ẞ" : key.toUpperCase() : key;
        button(row, character, () => edit(character));
      }
      keyboard.append(row);
    }
    const row = document.createElement("div");
    row.className = "keyboard-row keyboard-actions";
    button(row, symbols ? "ABC" : "123", () => { symbols = !symbols; render(); });
    button(row, shift ? "Shift on" : "Shift", () => { shift = !shift; render(); });
    button(row, "Space", () => edit(" "));
    button(row, "Backspace", () => edit("Backspace"));
    button(row, "Enter", () => edit("\n"));
    keyboard.append(row);
  }

  function button(row, label, action) {
    const key = document.createElement("button");
    key.type = "button";
    key.textContent = label;
    key.addEventListener("pointerdown", event => event.preventDefault());
    key.addEventListener("click", action);
    row.append(key);
  }

  document.addEventListener("focusin", ({ target }) => { if (editable(target)) field = target; });
  document.addEventListener("pointerup", event => {
    if (event.pointerType === "touch" && editable(event.target)) { field = event.target; show(true); }
  });
  toggle.addEventListener("pointerdown", event => event.preventDefault());
  toggle.addEventListener("click", () => show(keyboard.hidden));
  toggle.hidden = false;
  render();
}
