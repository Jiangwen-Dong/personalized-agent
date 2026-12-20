"use strict";

const $ = id => document.getElementById(id);
const paths = {
  panel: "M5 4h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V6q0-2 2-2 M9 4v16",
  compose: "M12 4H6q-2 0-2 2v12q0 2 2 2h12q2 0 2-2v-6 M10 14l1-4 8-8 3 3-8 8-4 1Z",
  search: "M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0 M15 15l6 6",
  database: "M4 6a8 3 0 1 0 16 0 8 3 0 1 0-16 0 M4 6v12a8 3 0 1 0 16 0V6 M4 12a8 3 0 1 0 16 0",
  book: "M12 6q-3-3-10-2v15q7-1 10 2 3-3 10-2V4q-7-1-10 2v15",
  chevron: "m9 6 6 6-6 6", down: "m6 9 6 6 6-6", up: "M12 20V4m-7 7 7-7 7 7",
  settings: "M3 7h4m4 0h10M3 17h10m4 0h4 M7 7a2 2 0 1 0 4 0 2 2 0 1 0-4 0 M13 17a2 2 0 1 0 4 0 2 2 0 1 0-4 0",
  clip: "m20 11-8 8a6 6 0 0 1-8.5-8.5l8-8a4 4 0 0 1 5.7 5.7l-8 8a2 2 0 0 1-2.8-2.8l7.3-7.3",
  folder: "M3 5q0-1 1-1h6l2 3h8q1 0 1 1v11q0 1-1 1H4q-1 0-1-1Z",
  brain: "M12 5a3 3 0 0 0-6 0 4 4 0 0 0-2 7 4 4 0 0 0 2 7 3 3 0 0 0 6 0V5a3 3 0 0 1 6 0 4 4 0 0 1 2 7 4 4 0 0 1-2 7 3 3 0 0 1-6 0M9 8q3 1 3 4m0 4q1-3 4-3M4 12l2 1m14-1-2-1",
  list: "m3 6 2 2 4-5 M12 6h9M3 13l2 2 4-5m3 3h9M4 20h2m6 0h9",
  clock: "M21.5 12a9.5 9.5 0 1 1-19 0 9.5 9.5 0 1 1 19 0M12 6v6l4 2",
  calculator: "M6 2h12q2 0 2 2v16q0 2-2 2H6q-2 0-2-2V4q0-2 2-2M8 7h8M8 12h.1m3.9 0h.1m3.9 0h.1M8 17h.1m3.9 0h.1m3.9 0h.1",
  stop: "M7 7h10v10H7Z", x: "M6 6l12 12M6 18 18 6", plus: "M12 4v16M4 12h16",
  trash: "M3 6h18M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7",
  copy: "M9 9h12v12H9ZM15 6V3H3v12h3",
  like: "M3 10v10h4V10ZM7 11l5-9q3 0 3 3l-1 5h6q2 0 1.5 2L19 20H7",
  dislike: "M3 14V4h4v10ZM7 13l5 9q3 0 3-3l-1-5h6q2 0 1.5-2L19 4H7",
  tick: "m4 12 5 5L20 6",
};

function elem(tag, text, cls) {
  const node = document.createElement(tag);
  if (text != null) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}
const svgNS = "http://www.w3.org/2000/svg";
function icon(name) {
  const svg = document.createElementNS(svgNS, "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  const path = document.createElementNS(svgNS, "path");
  path.setAttribute("d", paths[name]);
  path.setAttribute("fill", name === "stop" ? "currentColor" : "none");
  path.setAttribute("stroke", "currentColor");
  path.setAttribute("stroke-linecap", "round");
  path.setAttribute("stroke-linejoin", "round");
  svg.append(path);
  return svg;
}
document.querySelectorAll("[data-icon]").forEach(node => node.prepend(icon(node.dataset.icon)));
for (let i = 0; i < 36; i++) {
  const line = document.createElementNS(svgNS, "ellipse");
  const theta = i * Math.PI / 18;
  const x = 25 * Math.cos(theta), y = 14 * Math.sin(2 * theta);
  line.setAttribute("rx", 34 + 4 * Math.sin(theta));
  line.setAttribute("ry", 18 + 5 * Math.cos(theta));
  line.setAttribute("transform", "translate(" + x + " " + y + ") rotate(" + (i * 5 - 35) + ")");
  $("wave").querySelector("g").append(line);
}

function btn(text, fn, cls = "", image = "") {
  const b = elem("button", text, cls);
  b.type = "button";
  if (image) b.prepend(icon(image));
  b.onclick = () => safely(fn);
  return b;
}
function action(label, image, fn) {
  const b = btn("", fn, "icon", image);
  b.title = label;
  b.setAttribute("aria-label", label);
  return b;
}
function row(...children) {
  const r = elem("div", null, "row");
  r.append(...children);
  return r;
}
function notice(text = "") {
  $("notice").hidden = !text;
  $("notice").textContent = text;
}
async function safely(fn) {
  try {
    $("error").textContent = "";
    await fn();
  } catch (error) {
    if ($("modal").open) $("error").textContent = error.message;
    else if ($("drawer").open) modal("Unable to update", elem("p", error.message));
    else notice(error.message);
  }
}
function modal(title, ...nodes) {
  $("error").textContent = "";
  $("modalTitle").textContent = title;
  $("content").replaceChildren(...nodes);
  if (!$("modal").open) $("modal").showModal();
}
const closeModal = () => $("modal").close();
$("closeModal").onclick = closeModal;
$("closeDrawer").onclick = () => $("drawer").close();

if (location.hash.length > 1) {
  sessionStorage.setItem("access", location.hash.slice(1));
  history.replaceState(null, "", "/");
}
async function post(path, data = {}) {
  const response = await fetch("/api/" + path, {
    method: "POST", body: JSON.stringify(data),
    headers: {"Content-Type": "application/json", Authorization: "Bearer " + sessionStorage.getItem("access")},
  });
  if (path === "turn" && response.ok) return response.body;
  const result = await response.json();
  if (result.error) throw new Error(result.error);
  return result;
}

function blank(project = "Personal") {
  return {project, purpose: "General", memory: false, notes: [], memories: [], turns: []};
}
let state = blank(), listing = {chats: []}, running = null;
const isGuide = () => listing.model === "Offline guide";
const idAndVersion = () => ({id: state.id, version: state.version});
const examples = () => isGuide() ? [
  "Plan a project proposal", "Slot 45 09:00-12:00 busy 09:30-10:00", "Calculate (18 / 24) * 100",
  "Remember project codename = Juniper", "Search codename", "Next step",
] : [
  "Make a three-step plan to prepare a research presentation.",
  "I work 09:00 to 12:00. My only busy time is 09:30-10:00. Find the first free 45 minutes.",
  "Use the calculator to compute (18 / 24) * 100.", "Remember our project codename is Juniper.",
  "What is our project codename?", "What is the next incomplete step in my plan?",
];

function setPrompt(text) {
  $("prompt").value = text;
  $("prompt").dispatchEvent(new Event("input"));
  if (!running) $("prompt").focus();
}
function closeNav() { document.body.classList.remove("nav-open"); }
function canChange() {
  if (running) throw new Error("Stop the current turn before switching chats or editing context.");
}
async function refresh(id = state.id, scroll = false) {
  const [index, next] = await Promise.all([post("list"), id ? post("open", {id}) : null]);
  listing = index;
  if (next) state = next;
  render(scroll);
}
async function openChat(id) {
  canChange();
  closeModal();
  closeNav();
  await refresh(id, true);
  setPrompt("");
  notice();
}
function newChat() {
  canChange();
  state = blank(state.project);
  closeNav();
  closeModal();
  $("drawer").close();
  notice();
  render();
  setPrompt("");
}
async function ensureChat() {
  if (!state.id) {
    const {project, purpose, memory} = state;
    const {id} = await post("create", {project, purpose, memory});
    state = await post("open", {id});
  }
}
async function change(action, fields) {
  canChange();
  await ensureChat();
  try {
    await post("change", {...idAndVersion(), action, fields});
  } finally {
    await refresh();
  }
  closeModal();
}
function deleteChat(chat) {
  modal("Delete this chat?", elem("p", "This removes its messages, checklist and attached notes. Approved project memories stay available separately."),
    row(btn("Cancel", closeModal, "secondary"), btn("Delete chat", async () => {
      canChange();
      const version = chat.id === state.id ? state.version : (await post("open", {id: chat.id})).version;
      await post("change", {id: chat.id, version, action: "delete", fields: {}});
      if (chat.id === state.id) newChat();
      closeModal();
      await refresh();
    }, "danger secondary")));
}
function historyList(target, term = "") {
  target.replaceChildren();
  for (const chat of listing.chats) {
    const title = chat.title || "New chat";
    if (!(title + " " + chat.project).toLowerCase().includes(term.toLowerCase())) continue;
    const item = elem("div", null, "entry" + (chat.id === state.id ? " active" : ""));
    const link = btn("", () => openChat(chat.id));
    link.append(elem("span", title));
    link.title = chat.project + " · " + title;
    item.append(link, action("Delete chat", "trash", () => deleteChat(chat)));
    target.append(item);
  }
  if (!target.childElementCount) target.append(elem("p", term ? "No matches." : "Your chats will appear here."));
}
function field(title, value, size, multiline = false) {
  const label = elem("label", title);
  const input = elem(multiline ? "textarea" : "input");
  input.maxLength = size;
  input.value = value;
  input.required = true;
  label.append(input);
  return {label, input};
}
function form(handler, ...nodes) {
  const box = elem("form");
  box.append(...nodes);
  box.onsubmit = event => {
    event.preventDefault();
    const submit = box.querySelector("[type=submit]");
    submit.disabled = true;
    safely(handler).finally(() => { submit.disabled = false; });
  };
  return box;
}
function submit(label) {
  const b = elem("button", label, "primary");
  b.type = "submit";
  return b;
}
function scopeEditor() {
  canChange();
  if (state.id) return showContext();
  const project = field("Project", state.project, 60);
  const purpose = field("Purpose", state.purpose, 100);
  function choices(input, values) {
    const container = elem("div");
    for (const value of values.slice(0, 5)) {
      container.append(btn(value, () => { input.value = value; }, "secondary"));
    }
    return container;
  }
  const projects = [...new Set(["Personal", ...listing.chats.map(c => c.project)])];
  modal("Set up this chat", elem("p", "Choose a project for shared memories and give this chat a purpose in your own words."),
    form(() => {
      const name = project.input.value.trim(), goal = purpose.input.value.trim();
      if (!name || !goal) throw new Error("Enter a project and purpose.");
      state.project = name;
      state.purpose = goal;
      render();
      closeModal();
    }, project.label, choices(project.input, projects), purpose.label,
    choices(purpose.input, ["General", "Research", "Proposal", "Daily planning"]), elem("p"), submit("Apply")));
}
function memoryEditor(item = {}, edit = false, draft = null) {
  const key = field("Label", item.key || "", 60);
  const value = field("Fact or preference", item.value || "", 400, true);
  modal(edit ? "Edit memory" : "Review memory",
    elem("p", "Available to chats in “" + state.project + "” only when project memory is enabled."),
    form(() => change("save", {key: key.input.value, value: value.input.value,
      ...(edit ? {id: item.id, revision: item.revision} : {}), ...(draft ? {draft} : {})}),
      key.label, value.label, submit(edit ? "Save changes" : "Save memory")));
}
function noteEditor(name = "", body = "") {
  const title = field("Name", name, 100), text = field("Text", body, 16000, true);
  modal("Attach a note", elem("p", "Review the text. Only this copy will be searchable in this chat. Limit 16,000 characters."),
    form(() => change("attach", {name: title.input.value, body: text.input.value}),
      title.label, text.label, submit("Attach to chat")));
}
async function inspectSource(source) {
  const record = await post("source", {...idAndVersion(), source});
  modal("Source " + record.id, elem("p", "From your current approved context."),
    elem("div", record.text, "sourceText"));
}
function planEditor() {
  canChange();
  const plan = state.plan;
  const title = field("Title", plan?.title || "", 100);
  const steps = field("Steps, one per line", plan?.steps.join("\n") || "", 1500, true);
  steps.input.rows = 7;
  modal(plan ? "Edit plan" : "New plan",
    elem("p", "Use 2–8 steps. Unchanged steps keep their checkmarks, even if you reorder them."),
    form(() => change("edit_plan", {title: title.input.value,
      steps: steps.input.value.split("\n").map(line => line.trim()).filter(Boolean)}),
    title.label, steps.label, submit("Save plan")));
}
function confirmChange(title, message, label, actionName, data) {
  modal(title, elem("p", message), row(btn("Cancel", closeModal, "secondary"),
    btn(label, () => change(actionName, data), "danger secondary")));
}
const revoke = "Prior messages remain visible but leave model context. Any current plan becomes private to you.";
function showContext() {
  $("drawerTitle").textContent = "Chat context";
  const target = $("settings");
  const scope = elem("section"), memory = elem("section"), notes = elem("section");
  scope.append(elem("h3", state.project + " · " + state.purpose),
    elem("p", "Only this conversation and the sources below can inform replies. The assistant cannot browse your device or calendar."),
    btn(state.id ? "Start another chat" : "Edit project and purpose", () => {
      $("drawer").close();
      state.id ? newChat() : scopeEditor();
    }, "secondary"));
  scope.append(btn(state.plan ? "Edit plan" : "New plan", planEditor, "", "list"));
  const toggle = btn("", () => state.memory ?
    confirmChange("Disable memory?", revoke, "Disable", "access", {memory: false}) :
    change("access", {memory: true}), "switch");
  toggle.setAttribute("role", "switch");
  toggle.setAttribute("aria-checked", String(state.memory));
  toggle.setAttribute("aria-label", "Project memory");
  memory.append(row(elem("h3", "Project memory"), toggle),
    elem("p", "Allow searches of approved facts in “" + state.project + "”. New chats start with memory off."));
  if (state.memory) {
    memory.append(btn("Add memory", () => memoryEditor(), "secondary", "plus"));
    for (const m of state.memories) {
      const card = elem("div", null, "record");
      card.append(row(elem("strong", m.key + " · v" + m.revision),
        action("Edit memory", "compose", () => memoryEditor(m, true)),
        action("Forget memory", "trash", () => confirmChange("Forget “" + m.key + "”?",
          "Remove the saved fact from this project. " + revoke, "Forget", "forget", {id: m.id, revision: m.revision}))),
        elem("p", m.value));
      memory.append(card);
    }
  }
  notes.append(elem("h3", "Attached notes"), elem("p", "Text for this chat only. Remove a note to revoke access."),
    btn("Paste text", () => noteEditor(), "secondary", "plus"), btn("Choose file", () => $("file").click(), "", "clip"));
  for (const n of state.notes) {
    const card = elem("div", null, "record");
    card.append(row(elem("strong", n.name), action("Read note", "book", () => inspectSource("N" + n.id)),
      action("Detach note", "trash", () =>
      confirmChange("Remove “" + n.name + "”?", revoke, "Remove", "detach", {id: n.id}))),
      elem("p", "N" + n.id + " · " + n.size + " characters"));
    notes.append(card);
  }
  target.replaceChildren(scope, memory, notes);
  if (!$("drawer").open) $("drawer").showModal();
}
$("file").onchange = () => safely(async () => {
  const f = $("file").files[0];
  $("file").value = "";
  if (!f) return;
  canChange();
  if (f.size > 64000 || !/\.(txt|md)$/i.test(f.name)) throw new Error("Choose a small .txt or .md file.");
  const text = await f.text();
  if (text.length > 16000) throw new Error("Select up to 16,000 characters and use Paste text in Context.");
  noteEditor(f.name, text);
});

function checklist() {
  const plan = state.plan;
  const target = $("plan");
  const expanded = target.querySelector("details")?.open;
  target.replaceChildren();
  if (!plan) return;
  const box = elem("details", null, "checklist");
  box.open = expanded ?? true;
  const progress = plan.done.filter(Boolean).length + "/" + plan.steps.length;
  box.append(elem("summary", plan.title + "  ·  " + progress));
  if (plan.hidden) box.append(elem("p", "Only you can see this plan after the change in access."));
  plan.steps.forEach((step, index) => {
    const label = elem("label");
    const cb = elem("input");
    cb.type = "checkbox";
    cb.checked = plan.done[index];
    cb.disabled = !!running;
    cb.onchange = () => safely(() => change("check", {index, done: cb.checked}));
    label.append(cb, elem("span", step));
    box.append(label);
  });
  box.append(btn("Edit plan", planEditor, "secondary", "compose"),
    btn("Clear plan", () => confirmChange("Clear plan?", "This removes the active checklist. Prior messages remain in this chat.", "Clear", "clear_plan", {}), "danger"));
  target.append(box);
}

// Render a small Markdown subset using text nodes. Model and note text never become HTML.
function rich(text) {
  const out = elem("div", null, "reply");
  text.split(/```/).forEach((part, i) => {
    if (i % 2) out.append(elem("pre", part.trim()));
    else {
      for (const p of part.split(/(\*\*[^*\n]+\*\*|`[^`\n]+`|^#{1,4} .+$)/gm)) {
        if (/^\*\*.+\*\*$/.test(p)) out.append(elem("strong", p.slice(2,-2)));
        else if (/^`.+`$/.test(p)) out.append(elem("code", p.slice(1,-1)));
        else if (/^#{1,4} /.test(p)) out.append(elem("strong", p.replace(/^#+ /, "")));
        else out.append(p);
      }
    }
  });
  return out;
}
const labels = {search: "Search", find_slot: "Schedule", calculate: "Calculator", read_plan: "Plan progress",
  create_plan: "Checklist", propose_memory: "Memory draft", unknown: "Unknown tool", format: "Response format"};
function trace(turn) {
  const details = elem("details", null, "trace");
  const r = turn.report;
  const names = r.events.map(e => labels[e.name] || e.name);
  details.append(elem("summary", (names.join(" → ") || turn.model) + " · " + (r.elapsed_ms / 1000).toFixed(2) + " s"));
  for (const event of r.events) {
    details.append(elem("div", [labels[event.name], event.status.replaceAll("_", " "), event.evidence,
      event.bound ? "Intervals and duration corrected from your message" : "",
      event.ms + " ms"].filter(Boolean).join(" · ")));
  }
  const tokens = r.input_tokens == null ? "" : " · " + r.input_tokens + " in / " + r.output_tokens + " out";
  const decisions = r.decisions + (r.decisions === 1 ? " decision" : " decisions");
  details.append(elem("div", turn.model + " · " + decisions + tokens + " · " + r.stop));
  return details;
}
function assistant() {
  const outer = elem("div", null, "assistant"), inner = elem("div"), img = elem("img");
  img.src = "/mark.svg";
  img.alt = "Agent";
  outer.append(img, inner);
  $("conversation").append(outer);
  return inner;
}
function displayTurn(turn) {
  $("conversation").append(elem("div", turn.prompt, "user"));
  const target = assistant();
  target.append(trace(turn), rich(turn.answer));
  const sources = new Set(turn.report.events.filter(e => e.name === "search" && e.evidence)
    .flatMap(e => e.evidence.split(", ")));
  if (sources.size) {
    const citations = elem("div", null, "citations");
    sources.forEach(id => citations.append(btn(id, () => inspectSource(id), "", "book")));
    target.append(citations);
  }
  if (turn.draft) {
    const card = elem("div", null, "suggestion");
    card.append(elem("strong", turn.draft.key), elem("p", turn.draft.value),
      btn("Review & save", () => memoryEditor(turn.draft, false, turn.id), "primary"),
      btn("Dismiss", () => change("dismiss", {id: turn.id})));
    target.append(card);
  }
  const actions = elem("div", null, "actions");
  const copy = action("Copy answer", "copy", async () => {
    await navigator.clipboard.writeText(turn.answer);
    copy.replaceChildren(icon("tick"));
    setTimeout(() => copy.replaceChildren(icon("copy")), 1500);
  });
  actions.append(copy);
  for (const [value, image, title] of [[1,"like","Helpful"],[-1,"dislike","Unhelpful"]]) {
    const active = turn.rating === value;
    const b = action(title, image, () => change("rate", {id: turn.id, rating: active ? 0 : value}));
    b.classList.toggle("selected", active);
    b.setAttribute("aria-pressed", String(active));
    actions.append(b);
  }
  target.append(actions);
}
function bottom() {
  $("scroll").scrollTop = $("scroll").scrollHeight;
}
function render(scroll = false) {
  const home = !state.turns.length && !running;
  document.body.classList.toggle("home", home);
  $("model").textContent = listing.model;
  $("location").textContent = listing.persistent ? "Local storage" : "Temporary session";
  $("caption").textContent = isGuide() ? "Offline examples only. Start with Qwen for free-form chat." :
    "Runs locally. Check important answers and tool results.";
  $("project").querySelector("span").textContent = state.project;
  $("purpose").querySelector("span").textContent = state.purpose;
  $("memory").querySelector("span").textContent = "Memory " + (state.memory ? "on" : "off");
  $("memory").title = $("memory").textContent;
  $("memory").classList.toggle("on", state.memory);
  $("count").textContent = state.notes.length + state.memories.length;
  $("count").hidden = !Number($("count").textContent);
  $("files").replaceChildren(...state.notes.map(note => btn(note.name, showContext, "", "clip")));
  historyList($("history"));
  const previous = $("scroll").scrollTop;
  $("conversation").replaceChildren();
  state.turns.forEach(displayTurn);
  if ($("drawer").open) showContext();
  checklist();
  $("send").hidden = !!running;
  $("stop").hidden = !running;
  $("send").disabled = !!running || !$("prompt").value.trim();
  for (const id of ["attach", "project", "purpose", "memory", "context", "new", "mobileNew"]) {
    $(id).disabled = !!running;
  }
  if (scroll) bottom();
  else $("scroll").scrollTop = previous;
}
async function send() {
  const prompt = $("prompt").value.trim();
  if (running || !prompt || !listing.model) return;
  notice();
  const request = crypto.randomUUID();
  running = request;
  setPrompt("");
  render();
  $("conversation").append(elem("div", prompt, "user"));
  const status = elem("div", "Starting…", "thinking");
  assistant().append(status);
  bottom();
  let done = false;
  try {
    await ensureChat();
    const stream = await post("turn", {...idAndVersion(), prompt, request});
    const reader = stream.pipeThrough(new TextDecoderStream()).getReader();
    let buffer = "", lastTool = "";
    while (true) {
      const part = await reader.read();
      if (part.done) break;
      buffer += part.value;
      const lines = buffer.split("\n");
      buffer = lines.pop();
      for (const line of lines) {
        const event = JSON.parse(line);
        if (event.error) throw new Error(event.error);
        if (event.type === "cancelled") throw new Error("Generation stopped. No changes were applied.");
        if (event.type === "done") done = true;
        if (event.type === "tool") lastTool = (labels[event.name] || event.name) + " · " + event.status.replaceAll("_"," ") + " · ";
        status.textContent = lastTool + (event.step > 1 ? "Checking result…" : "Working…");
        $("live").textContent = status.textContent;
      }
    }
    if (!done) throw new Error("Connection lost. Check the conversation before retrying.");
  } finally {
    running = null;
    if (!done && !$("prompt").value.trim()) setPrompt(prompt);
    render();
    await refresh(state.id, true);
    const last = state.turns.at(-1);
    $("live").textContent = done && last ? last.answer : "Stopped";
  }
}
$("prompt").oninput = () => {
  const input = $("prompt");
  input.style.height = "auto";
  input.style.height = input.scrollHeight + "px";
  $("send").disabled = !!running || !input.value.trim();
  notice();
};
$("prompt").onkeydown = e => {
  if (e.key === "Enter" && !e.isComposing && !e.shiftKey) {
    e.preventDefault();
    safely(send);
  }
};
$("composer").onsubmit = e => { e.preventDefault(); safely(send); };
$("stop").onclick = () => safely(async () => {
  const result = await post("cancel", {request: running});
  if (!result.cancelled && running) notice("The model is starting or already finished. Try stopping again.");
});
$("collapse").onclick = () => {
  closeNav();
  if (!matchMedia("(max-width:780px)").matches) document.body.classList.add("collapsed");
};
$("expand").onclick = () => {
  document.body.classList.remove("collapsed");
  if (matchMedia("(max-width:780px)").matches) document.body.classList.add("nav-open");
};
$("shade").onclick = closeNav;
$("new").onclick = $("mobileNew").onclick = () => safely(newChat);
$("project").onclick = $("purpose").onclick = () => safely(scopeEditor);
$("memory").onclick = $("context").onclick = showContext;
$("attach").onclick = () => $("file").click();
$("search").onclick = () => {
  closeNav();
  const filter = field("Title or project", "", 100);
  const results = elem("div");
  filter.input.oninput = () => historyList(results, filter.input.value);
  filter.input.oninput();
  modal("Search chats", filter.label, results);
  filter.input.focus();
};
$("storage").onclick = () => modal($("location").textContent,
  elem("p", listing.persistent ? "This server saves conversations, ratings, notes, plans and approved memories in your local SQLite database." :
    "This session uses memory only. All chats and approved memories disappear when the server stops."),
  elem("p", "Use the trash icon next to a chat to remove it. Manage project memories separately in Context. Your ratings stay here."),
  btn("Open context", () => { closeNav(); closeModal(); showContext(); }, "secondary"));
$("help").onclick = $("modelButton").onclick = () => modal(listing.model || "Connect",
  elem("p", isGuide() ? "This is a rule-based tour. Try the exact formats below. For a live language model, start the server with --model qwen." :
    "A local language model chooses tools and sees their results. Open the line above a reply to inspect a turn."),
  elem("p", "Pick a project and purpose before sending. Enable memory in Context to save and recall facts in the same project. To try an example, select a prompt."),
  ...examples().map(example => btn(example, () => { closeModal(); closeNav(); setPrompt(example); }, "example")));
["starterPlan","starterTime","starterCalc"].forEach((id, i) => {
  $(id).onclick = () => setPrompt(examples()[i]);
});
document.addEventListener("keydown", e => {
  if (e.key === "Escape") closeNav();
  if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k" && !$("modal").open && !$("drawer").open) {
    e.preventDefault();
    safely(newChat);
  }
});
document.body.classList.add("home");
safely(() => refresh());
