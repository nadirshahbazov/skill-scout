"use strict";

const $ = (id) => document.getElementById(id);
const element = (tag, text, className) => {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
};
const MEBIBYTE = 1024 * 1024;
const SUPPORTED = /\.(jsonl|ndjson|json|txt|md|markdown)$/i;
const findingTypes = {
  request: "Repeated request",
  workflow: "Repeated workflow",
  correction: "Repeated correction",
  teaching: "Repeated instruction",
};

let token = null;
let state = {report: null, reviews: {}};
let filter = "open";
let busy = false;
const evidenceOpened = new Set();
const draftEdits = new Map();

function action(label, className, handler) {
  const button = element("button", label, className);
  button.type = "button";
  button.dataset.mutation = "";
  button.addEventListener("click", handler);
  return button;
}

function updateControls() {
  const disabled = !token || busy;
  document.querySelectorAll("[data-mutation]").forEach((button) => {
    button.disabled = disabled || button.dataset.draftDirty === "true";
  });
  document.querySelectorAll(".draft-form input, .draft-form textarea").forEach((field) => {
    field.readOnly = busy;
  });
  for (const id of ["scan-button", "demo-button", "clear-session", "chat-files", "pasted"]) {
    $(id).disabled = disabled;
  }
  $("retry-session").disabled = busy;
  $("scan-form").setAttribute("aria-busy", String(busy));
  $("findings-content").setAttribute("aria-busy", String(busy));
}

function showStatus(message) {
  $("request-status").textContent = message;
}

function showError(message = "") {
  const error = $("request-error");
  error.textContent = message;
  error.hidden = !message;
  if (message) error.focus();
}

async function request(path, options = {}) {
  let response;
  try {
    response = await fetch(path, {credentials: "same-origin", cache: "no-store", ...options});
  } catch {
    throw new Error("Could not reach Skill Scout. Check that the local app is running and try again.");
  }
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    const message = error?.error?.message || error?.message || "The local request could not be completed.";
    if (response.status === 403) $("retry-session").hidden = false;
    throw new Error(message);
  }
  return response;
}

function mutate(path, body, method = "POST") {
  const headers = {"X-CSRF-Token": token};
  if (body instanceof FormData) {
    return request(path, {method, body, headers});
  }
  if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    return request(path, {method, body: JSON.stringify(body), headers});
  }
  return request(path, {method, headers});
}

async function runAction(message, operation) {
  if (busy || !token) return;
  busy = true;
  updateControls();
  showError();
  showStatus(message);
  try {
    await operation();
  } catch (error) {
    showStatus("");
    showError(error.message);
  } finally {
    busy = false;
    updateControls();
  }
}

async function refreshSession() {
  if (busy) return;
  busy = true;
  updateControls();
  showError();
  showStatus("Opening the local session…");
  try {
    const data = await (await request("/api/session")).json();
    if (token !== data.csrf_token) {
      draftEdits.clear();
      evidenceOpened.clear();
      filter = "open";
    }
    token = data.csrf_token;
    state = data.state;
    $("retry-session").hidden = true;
    render();
    showStatus("");
  } catch (error) {
    token = null;
    showStatus("");
    showError(error.message);
    $("retry-session").hidden = false;
  } finally {
    busy = false;
    updateControls();
  }
}

function namedCount(number, singular, plural = singular + "s") {
  return `${number} ${number === 1 ? singular : plural}`;
}

function statusOf(id) {
  return state.reviews[id]?.status ?? "open";
}

function renderMetrics(report) {
  const items = [
    ["Chats scanned", report.chat_count],
    ["Prompts reviewed", report.prompt_count],
    ["Findings", report.findings.length],
  ];
  $("scan-metrics").replaceChildren(...items.map(([label, value]) => {
    const group = element("div", undefined, "metric");
    group.append(element("dt", label), element("dd", value));
    return group;
  }));
}

function setFilter(newFilter) {
  filter = newFilter;
  render();
}

function pathFor(id, operation) {
  return `/api/findings/${encodeURIComponent(id)}/${operation}`;
}

function setState(result) {
  state = result.state ?? result;
}

async function changeFinding(finding, operation, message) {
  await runAction(message, async () => {
    const input = operation === "draft" ? {} : undefined;
    const response = await mutate(pathFor(finding.id, operation), input);
    setState(await response.json());
    if (operation === "draft") {
      evidenceOpened.add(finding.id);
      setFilter("draft");
      showStatus("Draft created. Review and save any edits before export.");
      const name = document.getElementById("draft-name-" + finding.id);
      name?.focus();
      return;
    }
    setFilter(operation === "dismiss" ? "dismissed" : statusOf(finding.id));
    showStatus(operation === "dismiss" ? "Finding dismissed." : "Finding restored.");
    $("findings-heading").focus({preventScroll: true});
  });
}

function makeEvidence(finding) {
  const details = element("details", undefined, "evidence");
  details.append(element("summary", "Evidence and examples"));
  const examples = element("ul", undefined, "evidence-list");
  for (const example of finding.examples ?? []) {
    const item = element("li");
    const chat = example.chat || "Chat excerpt";
    const label = example.date ? `${chat} · ${example.date}` : chat;
    item.append(element("p", label, "evidence-label"), element("blockquote", example.text));
    examples.append(item);
  }
  if (examples.childElementCount) {
    details.append(examples);
  } else {
    details.append(element("p", "No example excerpt is available.", "field-hint"));
  }
  details.open = evidenceOpened.has(finding.id);
  details.addEventListener("toggle", () => {
    if (details.open) {
      evidenceOpened.add(finding.id);
    } else {
      evidenceOpened.delete(finding.id);
    }
  });
  return details;
}

function makeDraftField(finding, key, labelText, value) {
  const wrapper = element("div", undefined, "field");
  const label = element("label", labelText);
  const input = document.createElement(key === "instructions" ? "textarea" : "input");
  input.name = key;
  input.id = `draft-${key}-${finding.id}`;
  input.required = true;
  input.value = value;
  label.htmlFor = input.id;
  if (key === "name") {
    input.type = "text";
    input.pattern = "[a-z0-9]+(?:-[a-z0-9]+)*";
    input.maxLength = 64;
    input.autocapitalize = "none";
    input.spellcheck = false;
  } else if (key === "description") {
    input.type = "text";
    input.maxLength = 1024;
  } else {
    input.rows = 7;
    input.maxLength = 12_000;
    input.addEventListener("input", () => {
      const tooManyLines = input.value.split("\n").length > 300;
      input.setCustomValidity(tooManyLines ? "Use no more than 300 lines of instructions." : "");
    });
  }
  wrapper.append(label, input);
  return wrapper;
}

function downloadSkill(blob) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = "SKILL.md";
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 15_000);
}

function makeDraft(finding, stored) {
  const form = element("form", undefined, "draft-form");
  form.setAttribute("aria-label", "Skill draft");
  const draft = draftEdits.get(finding.id) ?? stored;
  const fields = [["name", "Name"], ["description", "Description"], ["instructions", "Instructions"]];
  form.append(element("h4", "Skill draft", "draft-heading"));
  for (const [key, label] of fields) {
    form.append(makeDraftField(finding, key, label, draft[key]));
  }
  const values = () => Object.fromEntries(fields.map(([key]) => [key, form.elements[key].value]));
  const edits = element("p", "", "draft-hint");
  edits.id = `draft-edit-status-${finding.id}`;
  edits.setAttribute("aria-live", "polite");
  const buttons = element("div", undefined, "actions");
  const save = element("button", "Save draft", "button-primary");
  save.type = "submit";
  save.dataset.mutation = "";
  const exportButton = action("Export SKILL.md", "button-secondary", () => {
    runAction("Preparing the draft download…", async () => {
      const asset = await mutate(pathFor(finding.id, "export"), {});
      downloadSkill(await asset.blob());
      showStatus("SKILL.md download started.");
    });
  });
  exportButton.setAttribute("aria-describedby", edits.id);
  buttons.append(save, exportButton);
  form.append(edits, buttons);

  function trackEdits() {
    const current = values();
    const dirty = fields.some(([key]) => current[key] !== stored[key]);
    if (dirty) draftEdits.set(finding.id, current);
    else draftEdits.delete(finding.id);
    exportButton.dataset.draftDirty = String(dirty);
    edits.textContent = dirty
      ? "Save your edits to export this version."
      : "Export saves a SKILL.md file through your browser.";
    updateControls();
  }

  form.addEventListener("input", trackEdits);
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    runAction("Saving the draft…", async () => {
      const response = await mutate(pathFor(finding.id, "draft"), values());
      setState(await response.json());
      draftEdits.delete(finding.id);
      render();
      showStatus("Draft saved.");
      document.getElementById("draft-name-" + finding.id)?.focus({preventScroll: true});
    });
  });
  trackEdits();
  return form;
}

function findingCard(finding) {
  const article = element("article", undefined, "finding");
  article.append(
    element("p", findingTypes[finding.kind] ?? "Recurring pattern", "finding-type"),
    element("h3", finding.title),
    element("p", `Found in ${namedCount(finding.chat_count, "distinct chat")}.`, "finding-count"),
  );
  if (finding.keywords?.length) {
    const keywords = element("ul", undefined, "keyword-list");
    keywords.setAttribute("aria-label", "Shared terms");
    for (const keyword of finding.keywords) keywords.append(element("li", keyword));
    article.append(keywords);
  }
  article.append(makeEvidence(finding));

  const controls = element("div", undefined, "actions");
  const decision = state.reviews[finding.id];
  if (decision?.status === "dismissed") {
    controls.append(action("Restore", "button-secondary", () => {
      changeFinding(finding, "restore", "Restoring the finding…");
    }));
  } else {
    if (!decision?.draft) {
      controls.append(action("Create draft", "button-primary", () => {
        changeFinding(finding, "draft", "Creating a draft…");
      }));
    }
    controls.append(action("Dismiss", "button-secondary", () => {
      changeFinding(finding, "dismiss", "Dismissing the finding…");
    }));
  }
  article.append(controls);
  if (decision?.status === "draft" && decision.draft) article.append(makeDraft(finding, decision.draft));
  return article;
}

function render() {
  const report = state.report;
  $("report-empty").hidden = Boolean(report);
  $("report").hidden = !report;
  if (!report) {
    $("findings-content").replaceChildren();
    $("scan-metrics").replaceChildren();
    return;
  }
  renderMetrics(report);
  document.querySelectorAll("[data-filter]").forEach((button) => {
    button.setAttribute("aria-pressed", String(button.dataset.filter === filter));
  });
  const matches = report.findings.filter((finding) => statusOf(finding.id) === filter);
  const list = $("findings-content");
  if (matches.length) {
    list.replaceChildren(...matches.map(findingCard));
    updateControls();
    return;
  }
  const messages = {
    open: report.findings.length
      ? "No open findings. Review your drafts or restore a dismissed finding."
      : "No recurring patterns reached the threshold in this scan.",
    draft: "No skill drafts yet. Open a finding to create one.",
    dismissed: "No dismissed findings.",
  };
  list.replaceChildren(element("p", messages[filter], "findings-empty"));
}

function updateFileSummary() {
  const fileInput = $("chat-files");
  const summary = $("selected-files");
  const count = fileInput.files.length;
  summary.hidden = count === 0;
  summary.textContent = count ? `${namedCount(count, "file")} selected.` : "";
}

function submitScan() {
  const files = [...$("chat-files").files];
  const pasted = $("pasted").value.trim();
  if (!files.length && !pasted) throw new Error("Choose chat files or paste a conversation to scan.");
  if (files.length + Number(Boolean(pasted)) > 32) {
    throw new Error("Choose at most 32 chat inputs, including pasted text.");
  }
  if (files.some((file) => !SUPPORTED.test(file.name))) {
    throw new Error("Choose files in JSON, JSONL, NDJSON, TXT, or Markdown format.");
  }
  const pastedSize = new TextEncoder().encode(pasted).length;
  const sum = files.reduce((accumulator, file) => accumulator + file.size, pastedSize);
  if (pastedSize > MEBIBYTE || files.some((file) => file.size > MEBIBYTE) || sum > 8 * MEBIBYTE) {
    throw new Error("Keep inputs to 1 MiB each and 8 MiB in total.");
  }
  const body = new FormData();
  for (const file of files) body.append("files", file);
  if (pasted) body.append("pasted", pasted);
  return mutate("/api/scan", body);
}

async function showReport(response) {
  setState(await response.json());
  const available = new Set(state.report.findings.map((finding) => finding.id));
  for (const id of draftEdits.keys()) {
    if (!available.has(id) || !state.reviews[id]?.draft) draftEdits.delete(id);
  }
  for (const id of evidenceOpened) if (!available.has(id)) evidenceOpened.delete(id);
  $("scan-form").reset();
  updateFileSummary();
  setFilter("open");
  const {chat_count, findings} = state.report;
  showStatus(`Scan complete. ${namedCount(chat_count, "chat")} scanned and ${namedCount(findings.length, "finding")} identified.`);
  $("findings-heading").focus({preventScroll: true});
}

$("scan-form").addEventListener("submit", (event) => {
  event.preventDefault();
  runAction("Scanning the selected chats…", async () => showReport(await submitScan()));
});
$("demo-button").addEventListener("click", () => {
  runAction("Scanning fictional sample chats…", async () => showReport(await mutate("/api/demo")));
});
$("clear-session").addEventListener("click", () => {
  runAction("Clearing the local session…", async () => {
    const response = await mutate("/api/state", undefined, "DELETE");
    setState(response.status === 204 ? {report: null, reviews: {}} : await response.json());
    draftEdits.clear();
    evidenceOpened.clear();
    $("scan-form").reset();
    updateFileSummary();
    setFilter("open");
    showStatus("Session cleared.");
    $("findings-heading").focus({preventScroll: true});
  });
});
$("chat-files").addEventListener("change", updateFileSummary);
$("retry-session").addEventListener("click", refreshSession);
document.querySelectorAll("[data-filter]").forEach((button) => {
  button.addEventListener("click", () => setFilter(button.dataset.filter));
});
refreshSession();
