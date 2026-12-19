"use strict";

const OS_LABELS = { default: "Default", linux: "Linux", windows: "Windows", macos: "macOS" };

const ACTION_DEFAULTS = {
  none: {},
  passthrough: {},
  key: { keys: "" },
  text: { text: "" },
  app: { target: "" },
  url: { url: "" },
  command: { command: "" },
  system: { action: "lock" },
  clipboard: { text: "" },
  macro: { steps: [] },
};

const KEY_INFO = {
  power: "KEY_POWER (116) · HID 0x07/0x66 · report 0x01",
  voice: "KEY_SEARCH (217) · HID 0x0C/0x221 · report 0x02",
  up: "KEY_UP (103) · HID 0x07/0x52 · report 0x01",
  down: "KEY_DOWN (108) · HID 0x07/0x51 · report 0x01",
  left: "KEY_LEFT (105) · HID 0x07/0x50 · report 0x01",
  right: "KEY_RIGHT (106) · HID 0x07/0x4F · report 0x01",
  select: "KEY_KPENTER (96) · HID 0x07/0x58 · report 0x01",
  back: "KEY_BACK (158) · HID 0x07/0xF1 · report 0x01",
  home: "KEY_HOMEPAGE (172) · HID 0x0C/0x223 · report 0x02",
  menu: "KEY_MENU (139) · HID 0x0C/0x040 · report 0x02",
  rewind: "KEY_REWIND (168) · HID 0x0C/0x0B4 · report 0x02",
  playpause: "KEY_PLAYPAUSE (164) · HID 0x0C/0x0CD · report 0x02",
  fastforward: "KEY_FASTFORWARD (208) · HID 0x0C/0x0B3 · report 0x02",
  mute: "KEY_MUTE (113) · HID 0x0C/0x0E2 · report 0x02",
  volup: "KEY_VOLUMEUP (115) · HID 0x0C/0x0E9 · report 0x02",
  voldown: "KEY_VOLUMEDOWN (114) · HID 0x0C/0x0EA · report 0x02",
  guide: "KEY_PROGRAM (362) · HID 0x0C/0x08D · report 0x02",
  prime: "vendor report 0xEF / 0xA1 (no evdev key)",
  netflix: "vendor report 0xEF / 0xA2 (no evdev key)",
  disney: "vendor report 0xEF / 0xA3 (no evdev key)",
  amazonmusic: "vendor report 0xEF / 0xA4 (no evdev key)",
};

const S = {
  data: null,
  config: null,
  platform: "linux",
  button: "prime",
  tab: "default",
  es: null,
  saveTimer: null,
  previewTimer: null,
  previewSeq: 0,
  flashTimers: new Map(),
};

const $ = (id) => document.getElementById(id);

function toast(message, bad) {
  const el = $("toast");
  el.textContent = message;
  el.classList.toggle("bad", !!bad);
  el.classList.add("show");
  clearTimeout(toast._timer);
  toast._timer = setTimeout(() => el.classList.remove("show"), 1800);
}

function deepCopy(obj) {
  return JSON.parse(JSON.stringify(obj));
}

function buttonMeta(id) {
  return (S.data.buttons || []).find((b) => b.id === id) || { id, label: id };
}

function mappingEntry(button) {
  let entry = S.config.mappings[button];
  if (!entry) {
    entry = { default: { type: "none" } };
    S.config.mappings[button] = entry;
  }
  if (!entry.default) entry.default = { type: "none" };
  return entry;
}

function currentAction() {
  const entry = mappingEntry(S.button);
  if (S.tab === "default") return entry.default;
  return entry[S.tab] || null;
}

function setCurrentAction(action) {
  const entry = mappingEntry(S.button);
  if (S.tab === "default") entry.default = action;
  else entry[S.tab] = action;
  scheduleSave();
  schedulePreview();
}

// ---------------------------------------------------------------- macro utils
function macroLines(steps) {
  if (!Array.isArray(steps)) return "";
  return steps
    .map((step) => {
      if (!step || typeof step !== "object") return null;
      switch (step.type) {
        case "delay": return `delay ${step.ms ?? 0}`;
        case "key": return `key ${step.keys ?? ""}`;
        case "text": return `text ${step.text ?? ""}`;
        case "app": return `app ${step.target ?? ""}`;
        case "url": return `url ${step.url ?? ""}`;
        case "command": return `command ${step.command ?? ""}`;
        case "system": return `system ${step.action ?? ""}`;
        case "clipboard": return `clipboard ${step.text ?? ""}`;
        default: return null;
      }
    })
    .filter((line) => line !== null)
    .join("\n");
}

function parseMacroLine(line) {
  const stripped = line.trim();
  if (!stripped || stripped.startsWith("#")) return null;
  const idx = stripped.indexOf(" ");
  let verb = idx === -1 ? stripped : stripped.slice(0, idx);
  let rest = idx === -1 ? "" : stripped.slice(idx + 1).trim();
  verb = verb.toLowerCase();
  switch (verb) {
    case "delay": {
      const ms = parseInt(rest, 10);
      if (Number.isNaN(ms)) return null;
      return { type: "delay", ms: Math.max(0, Math.min(ms, 600000)) };
    }
    case "key": return { type: "key", keys: rest };
    case "text": return { type: "text", text: rest };
    case "app": return { type: "app", target: rest };
    case "url": return { type: "url", url: rest };
    case "command": return { type: "command", command: rest };
    case "system":
      return (S.data.system_actions || []).some(([id]) => id === rest)
        ? { type: "system", action: rest }
        : null;
    case "clipboard": return { type: "clipboard", text: rest };
    default: return null;
  }
}

function parseMacroLines(text) {
  return text
    .split("\n")
    .map(parseMacroLine)
    .filter((step) => step !== null);
}

// -------------------------------------------------------------------- saving
function scheduleSave() {
  clearTimeout(S.saveTimer);
  S.saveTimer = setTimeout(saveNow, 350);
}

async function saveNow() {
  clearTimeout(S.saveTimer);
  S.saveTimer = null;
  try {
    const res = await fetch("/api/config", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ config: S.config }),
    });
    const data = await res.json();
    if (data.ok) toast("Saved");
    else toast("Save failed: " + (data.error || "unknown error"), true);
  } catch (err) {
    toast("Save failed: " + err, true);
  }
}

// ------------------------------------------------------------------- preview
function schedulePreview() {
  clearTimeout(S.previewTimer);
  S.previewTimer = setTimeout(refreshPreview, 200);
}

async function refreshPreview() {
  if (!S.data) return;
  const entry = mappingEntry(S.button);
  let action = currentAction();
  const platform = S.tab === "default" ? S.platform : S.tab;
  let inherited = false;
  if (!action) {
    action = entry.default;
    inherited = true;
  }
  $("previewPlatform").textContent = OS_LABELS[platform] + (inherited ? " · inherited default" : "");
  $("runNote").textContent =
    platform === S.platform
      ? `Run executes on this ${OS_LABELS[S.platform]} machine`
      : `Previewing ${OS_LABELS[platform]} — Run still executes on this ${OS_LABELS[S.platform]} machine`;

  const seq = ++S.previewSeq;
  try {
    const res = await fetch("/api/preview", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ action, button: S.button, platform }),
    });
    const data = await res.json();
    if (seq !== S.previewSeq) return;
    const lines = data.lines && data.lines.length ? data.lines : ["Do nothing"];
    $("previewLines").textContent = lines.join("\n");
  } catch (err) {
    if (seq === S.previewSeq) $("previewLines").textContent = "Preview failed: " + err;
  }
}

// -------------------------------------------------------------------- editor
function markSelected() {
  document.querySelectorAll("[data-button]").forEach((el) => {
    el.classList.toggle("selected", el.dataset.button === S.button);
  });
}

function selectButton(id) {
  S.button = id;
  markSelected();
  renderEditor();
  refreshPreview();
}

function renderTabs(entry) {
  const tabs = ["default", ...S.data.platforms];
  $("osTabs").innerHTML = tabs
    .map((tab) => {
      const active = tab === S.tab ? " active" : "";
      const dot = tab !== "default" && entry[tab] ? '<span class="dot" title="Override set"></span>' : "";
      const here = tab === S.platform ? '<span class="here">this PC</span>' : "";
      return `<button class="tab${active}" data-tab="${tab}">${OS_LABELS[tab]}${here}${dot}</button>`;
    })
    .join("");
  $("osTabs").querySelectorAll(".tab").forEach((el) => {
    el.addEventListener("click", () => {
      S.tab = el.dataset.tab;
      renderEditor();
      refreshPreview();
    });
  });
}

function renderEditor() {
  if (!S.data) return;
  const meta = buttonMeta(S.button);
  const entry = mappingEntry(S.button);
  $("editTitle").textContent = meta.label;
  $("editKey").textContent = KEY_INFO[S.button] || "";
  renderTabs(entry);

  const action = currentAction();
  const inheritBox = $("inheritBox");
  const overrideBtn = $("overrideBtn");
  const useDefaultBtn = $("useDefaultBtn");

  if (S.tab !== "default" && !action) {
    inheritBox.classList.remove("hidden");
    $("inheritMsg").innerHTML =
      `No <b>${OS_LABELS[S.tab]}</b> override — this button uses the <b>Default</b> action on ${OS_LABELS[S.tab]}.`;
    overrideBtn.textContent = `Customize for ${OS_LABELS[S.tab]}`;
    overrideBtn.classList.remove("hidden");
    useDefaultBtn.classList.add("hidden");
    $("actionEditor").innerHTML = '<div class="field"><label>Action</label><div style="color:var(--dim)">Inherited from Default — click Customize to override.</div></div>';
    return;
  }

  if (S.tab !== "default" && action) {
    inheritBox.classList.remove("hidden");
    $("inheritMsg").innerHTML = `Custom <b>${OS_LABELS[S.tab]}</b> override for this button.`;
    overrideBtn.classList.add("hidden");
    useDefaultBtn.classList.remove("hidden");
  } else {
    inheritBox.classList.add("hidden");
  }

  renderActionEditor(action || { type: "none" });
}

function renderActionEditor(action) {
  const container = $("actionEditor");
  const types = S.data.actions || [];
  const typeOptions = types
    .map((t) => `<option value="${t.type}"${t.type === action.type ? " selected" : ""}>${t.label}</option>`)
    .join("");
  container.innerHTML = `
    <div class="field">
      <label>What should this button do${S.tab === "default" ? "" : " on " + OS_LABELS[S.tab]}?</label>
      <select id="actionType">${typeOptions}</select>
    </div>
    <div id="fieldsBox"></div>
  `;
  $("actionType").addEventListener("change", (ev) => {
    const type = ev.target.value;
    const fresh = Object.assign({ type }, deepCopy(ACTION_DEFAULTS[type] || {}));
    setCurrentAction(fresh);
    renderEditor();
    refreshPreview();
  });
  renderFields(action);
}

function renderFields(action) {
  const box = $("fieldsBox");
  const spec = (S.data.actions || []).find((t) => t.type === action.type);
  if (!spec || !spec.fields || !spec.fields.length) {
    box.innerHTML = "";
    return;
  }
  box.innerHTML = "";
  spec.fields.forEach((field) => {
    const wrap = document.createElement("div");
    wrap.className = "field";
    const label = document.createElement("label");
    label.textContent = field.label;
    wrap.appendChild(label);

    let input;
    if (field.type === "select") {
      input = document.createElement("select");
      (field.options || []).forEach(([value, text]) => {
        const opt = document.createElement("option");
        opt.value = value;
        opt.textContent = text;
        if ((action[field.name] ?? "") === value) opt.selected = true;
        input.appendChild(opt);
      });
      input.addEventListener("change", () => {
        action[field.name] = input.value;
        setCurrentAction(action);
      });
    } else if (field.type === "textarea" || field.type === "lines") {
      input = document.createElement("textarea");
      input.value = field.type === "lines" ? macroLines(action[field.name]) : (action[field.name] ?? "");
      if (field.placeholder) input.placeholder = field.placeholder;
      input.addEventListener("input", () => {
        if (field.type === "lines") action[field.name] = parseMacroLines(input.value);
        else action[field.name] = input.value;
        setCurrentAction(action);
      });
    } else {
      input = document.createElement("input");
      input.type = "text";
      input.value = action[field.name] ?? "";
      if (field.placeholder) input.placeholder = field.placeholder;
      input.addEventListener("input", () => {
        action[field.name] = input.value;
        setCurrentAction(action);
      });
    }
    wrap.appendChild(input);
    if (field.hint) {
      const hint = document.createElement("div");
      hint.className = "hint";
      hint.textContent = field.hint;
      wrap.appendChild(hint);
    }
    box.appendChild(wrap);
  });
}

// ---------------------------------------------------------------------- logs
function logTime(ts) {
  const d = ts ? new Date(ts * 1000) : new Date();
  return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false });
}

function addLog(level, message, tag) {
  const list = $("logList");
  const row = document.createElement("div");
  row.className = "logitem " + (level || "");
  const t = document.createElement("span");
  t.className = "t";
  t.textContent = logTime();
  const m = document.createElement("span");
  m.className = "m";
  m.textContent = message;
  const g = document.createElement("span");
  g.className = "tag";
  g.textContent = tag || level || "";
  row.append(t, m, g);
  list.prepend(row);
  while (list.children.length > 120) list.lastChild.remove();
}

// -------------------------------------------------------------------- status
function updateStatus(status) {
  if (!status) return;
  S.data.status = status;
  const pill = $("devicePill");
  const connected = !!status.connected;
  pill.className = "pill " + (connected ? "ok" : "bad");
  pill.textContent = connected
    ? `remote connected${status.devices && status.devices.length ? " (" + status.devices.length + ")" : ""}`
    : "remote not found";
  pill.title = status.note || (status.devices || []).join(", ");
  const toggle = $("captureToggle");
  if (document.activeElement !== toggle) toggle.checked = !!status.capture;
  pill.classList.toggle("amber", connected && !status.capture);
  if (status.note && status.note.includes("permission")) {
    pill.textContent = "remote needs permissions";
  }
}

// -------------------------------------------------------------------- events
function flash(button, down) {
  const el = document.getElementById("btn-" + button);
  if (!el) return;
  clearTimeout(S.flashTimers.get(button));
  if (down) {
    el.classList.add("pressed");
    S.flashTimers.set(button, setTimeout(() => el.classList.remove("pressed"), 2500));
  } else {
    el.classList.remove("pressed");
  }
}

function handleEvent(msg) {
  if (msg.kind === "key") {
    flash(msg.button, msg.pressed);
    if (msg.pressed) addLog("key", `Pressed: ${buttonMeta(msg.button).label}`, "key");
  } else if (msg.kind === "action") {
    const label = buttonMeta(msg.button).label;
    if (msg.ok) addLog("action", `${label} → ${(msg.lines || []).join("; ") || "done"}`, "action");
    else addLog("error", `${label} failed: ${msg.error || "error"}`, "error");
  } else if (msg.kind === "log") {
    addLog(msg.level, msg.message, msg.level);
  } else if (msg.kind === "status") {
    updateStatus(msg.status);
  }
}

function connectEvents() {
  if (S.es) S.es.close();
  S.es = new EventSource("/events");
  S.es.onmessage = (ev) => {
    try {
      handleEvent(JSON.parse(ev.data));
    } catch (err) {
      /* ignore malformed events */
    }
  };
}

// ------------------------------------------------------------------- actions
async function runNow() {
  const action = currentAction();
  if (!action) {
    toast("No override on this tab — edit Default or customize first", true);
    return;
  }
  if (action.type === "none") {
    toast("This button does nothing");
    return;
  }
  if (
    action.type === "system" &&
    (S.data.destructive_system_actions || []).includes(action.action)
  ) {
    const label = action.action;
    if (!confirm(`Really run "${label}" on this computer?`)) return;
  }
  try {
    const res = await fetch("/api/test", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ action, button: S.button }),
    });
    const data = await res.json();
    if (data.ok) toast("Action executed");
    else toast("Action failed: " + (data.error || "error"), true);
  } catch (err) {
    toast("Action failed: " + err, true);
  }
}

// ---------------------------------------------------------------------- init
async function init() {
  const res = await fetch("/api/state");
  S.data = await res.json();
  S.config = S.data.config;
  S.platform = S.data.platform;

  $("platformPill").textContent = OS_LABELS[S.platform] || S.platform;
  $("configPath").textContent = S.data.config_path || "";
  $("presetSelect").innerHTML = (S.data.presets || [])
    .map((p) => `<option value="${p.id}">${p.label}</option>`)
    .join("");

  updateStatus(S.data.status);
  $("captureToggle").checked = !!S.data.status.capture;

  document.querySelectorAll("[data-button]").forEach((el) => {
    el.addEventListener("click", () => selectButton(el.dataset.button));
  });

  // editor events
  $("overrideBtn").addEventListener("click", () => {
    const entry = mappingEntry(S.button);
    entry[S.tab] = deepCopy(entry.default);
    renderEditor();
    scheduleSave();
    refreshPreview();
  });
  $("useDefaultBtn").addEventListener("click", () => {
    const entry = mappingEntry(S.button);
    delete entry[S.tab];
    renderEditor();
    scheduleSave();
    refreshPreview();
  });
  $("previewBtn").addEventListener("click", refreshPreview);
  $("runBtn").addEventListener("click", runNow);
  $("clearLogBtn").addEventListener("click", () => {
    $("logList").innerHTML = "";
  });

  // header controls
  $("captureToggle").addEventListener("change", async (ev) => {
    try {
      const r = await fetch("/api/capture", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ enabled: ev.target.checked }),
      });
      const data = await r.json();
      if (data.ok) {
        updateStatus(data.status);
        toast(data.status.capture ? "Capture on — mappings active" : "Capture off — remote behaves normally");
      }
    } catch (err) {
      toast("Capture toggle failed: " + err, true);
    }
  });

  $("applyPresetBtn").addEventListener("click", async () => {
    const id = $("presetSelect").value;
    if (!confirm("Replace all button mappings with this preset?")) return;
    try {
      const r = await fetch("/api/preset", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id }),
      });
      const data = await r.json();
      if (data.ok) {
        S.config = data.config;
        S.tab = "default";
        renderEditor();
        refreshPreview();
        toast("Preset applied");
      } else {
        toast("Preset failed: " + (data.error || "error"), true);
      }
    } catch (err) {
      toast("Preset failed: " + err, true);
    }
  });

  $("exportBtn").addEventListener("click", () => {
    const blob = new Blob([JSON.stringify(S.config, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "firetv-remote-mapper-config.json";
    a.click();
    URL.revokeObjectURL(url);
  });

  $("importBtn").addEventListener("click", () => $("importFile").click());
  $("importFile").addEventListener("change", async (ev) => {
    const file = ev.target.files[0];
    if (!file) return;
    ev.target.value = "";
    try {
      const text = await file.text();
      const parsed = JSON.parse(text);
      const r = await fetch("/api/config", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ config: parsed }),
      });
      const data = await r.json();
      if (data.ok) {
        S.config = data.config;
        S.tab = "default";
        renderEditor();
        refreshPreview();
        toast("Config imported");
      } else {
        toast("Import failed: " + (data.error || "error"), true);
      }
    } catch (err) {
      toast("Import failed: " + err, true);
    }
  });

  $("quitBtn").addEventListener("click", async () => {
    if (!confirm("Quit Remote Mapper and release the remote?")) return;
    try {
      await fetch("/api/quit", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
    } catch (err) {
      /* server exits */
    }
    if (S.es) S.es.close();
    $("quitOverlay").classList.remove("hidden");
  });

  // initial logs
  try {
    const lr = await fetch("/api/logs");
    const logs = await lr.json();
    (logs.logs || []).slice(-40).forEach((entry) => addLog(entry.level, entry.message, entry.level));
  } catch (err) {
    /* ignore */
  }

  selectButton(S.button);
  connectEvents();
  setInterval(async () => {
    try {
      const r = await fetch("/api/status");
      updateStatus(await r.json());
    } catch (err) {
      /* server unreachable */
    }
  }, 3000);
}

init();