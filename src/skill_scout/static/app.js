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
const reviewLabels = {pending: "To review", approved: "Approved", rejected: "Rejected"};

let token = null;
let state = {report: null, reviews: {}};
let filter = "pending";
let busy = false;
let reconnectRequired = false;
const evidenceOpened = new Set();
const reviewOpened = new Set();
const draftEdits = new Map();

function action(label, className, handler) {
  const button = element("button", label, className);
  button.type = "button";
  button.dataset.mutation = "";
  button.addEventListener("click", handler);
  return button;
}

function updateControls() {
  const disabled = !token || busy || reconnectRequired;
  document.querySelectorAll("[data-mutation]").forEach((button) => {
    button.disabled = disabled || button.dataset.unavailable === "true";
  });
  document.querySelectorAll(".draft-form input, .draft-form textarea").forEach((field) => {
    field.readOnly = disabled;
  });
  document.querySelectorAll("[data-filter], [data-review-toggle]").forEach((button) => {
    button.disabled = busy;
  });
  for (const id of ["scan-button", "demo-button", "clear-session", "chat-files", "pasted"]) {
    $(id).disabled = disabled;
  }
  $("retry-session").hidden = !reconnectRequired;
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
    const code = error?.error?.code ?? error?.code;
    if (response.status === 403 || code === "REVIEW_SUPERSEDED") {
      reconnectRequired = true;
      const guidance = draftEdits.size
        ? " Copy any unsaved edits before reconnecting."
        : " Reconnect to load the current review.";
      throw new Error(message + guidance);
    }
    throw new Error(message);
  }
  return response;
}

function mutate(path, body, {method = "POST", revision} = {}) {
  const headers = {"X-CSRF-Token": token};
  if (revision !== undefined) headers["X-Review-Revision"] = String(revision);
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
  if (busy || !token || reconnectRequired) return;
  busy = true;
  updateControls();
  showError();
  showStatus(message);
  try {
    return await operation();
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
  const reconnecting = reconnectRequired;
  busy = true;
  updateControls();
  showError();
  showStatus("Opening the local session…");
  try {
    const data = await (await request("/api/session")).json();
    if (token !== data.csrf_token) {
      draftEdits.clear();
      evidenceOpened.clear();
      reviewOpened.clear();
      filter = "pending";
    }
    token = data.csrf_token;
    setState(data.state);
    reconnectRequired = false;
    render();
    showStatus(reconnecting ? "Reconnected to local session." : "");
    if (reconnecting) $("findings-heading").focus({preventScroll: true});
  } catch (error) {
    token = null;
    reconnectRequired = true;
    showStatus("");
    showError(error.message);
  } finally {
    busy = false;
    updateControls();
  }
}

function namedCount(number, singular, plural = singular + "s") {
  return `${number} ${number === 1 ? singular : plural}`;
}

function statusOf(id) {
  return state.reviews[id].status;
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
  for (const [id, edit] of draftEdits) {
    if (state.reviews[id]?.revision !== edit.revision) draftEdits.delete(id);
  }
  for (const id of evidenceOpened) if (!state.reviews[id]) evidenceOpened.delete(id);
  for (const id of reviewOpened) if (!state.reviews[id]) reviewOpened.delete(id);
}

async function changeFinding(finding, review, operation, input) {
  const messages = {
    approve: ["Approving the skill…", "Skill approved."],
    reject: ["Rejecting the suggestion…", "Suggestion rejected."],
    restore: ["Reopening the suggestion…", "Suggestion reopened."],
    draft: ["Saving draft edits…", "Draft edits saved."],
  };
  const [inProgress, complete] = messages[operation];
  const focusTarget = await runAction(inProgress, async () => {
    const response = await mutate(pathFor(finding.id, operation), input, {revision: review.revision});
    setState(await response.json());
    draftEdits.delete(finding.id);
    if (operation === "reject") reviewOpened.delete(finding.id);
    else reviewOpened.add(finding.id);
    setFilter(statusOf(finding.id));
    showStatus(operation === "draft" && review.status === "approved"
      ? "Draft edits saved. Approve the updated draft before exporting."
      : complete);
    if (operation === "reject") return $(`reopen-review-${finding.id}`);
    if (operation === "approve") return $(`export-review-${finding.id}`);
    return $(`editor-heading-${finding.id}`);
  });
  focusTarget?.focus({preventScroll: true});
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

function makeDraft(finding, review) {
  const form = element("form", undefined, "draft-form");
  form.setAttribute("aria-label", "Skill draft");
  const stored = review.draft;
  const draft = draftEdits.get(finding.id)?.values ?? stored;
  const fields = [["name", "Name"], ["description", "Description"], ["instructions", "Instructions"]];
  const heading = element("h4", "Skill draft", "draft-heading");
  heading.id = `editor-heading-${finding.id}`;
  heading.tabIndex = -1;
  form.append(heading);
  for (const [key, label] of fields) {
    form.append(makeDraftField(finding, key, label, draft[key]));
  }
  const values = () => Object.fromEntries(fields.map(([key]) => [key, form.elements[key].value]));
  const edits = element("p", "", "draft-hint");
  edits.id = `draft-edit-status-${finding.id}`;
  edits.setAttribute("aria-live", "polite");
  const buttons = element("div", undefined, "actions");
  const save = element("button", "Save edits", "button-secondary");
  save.type = "submit";
  save.dataset.mutation = "";
  const approved = review.status === "approved";
  const approve = action("Approve skill", "button-primary", () => {
    changeFinding(finding, review, "approve");
  });
  const exportButton = action("Export SKILL.md", approved ? "button-primary" : "button-secondary", () => {
    runAction("Preparing the approved skill download…", async () => {
      const asset = await mutate(pathFor(finding.id, "export"), undefined, {revision: review.revision});
      downloadSkill(await asset.blob());
      showStatus("SKILL.md download started.");
    });
  });
  exportButton.id = `export-review-${finding.id}`;
  const reject = action("Reject suggestion", "button-danger", () => {
    if (draftEdits.has(finding.id) && !window.confirm("Reject this suggestion and discard its unsaved edits?")) return;
    changeFinding(finding, review, "reject");
  });
  for (const button of [save, approve, exportButton]) button.setAttribute("aria-describedby", edits.id);
  buttons.append(save);
  if (!approved) buttons.append(approve);
  buttons.append(exportButton, reject);
  form.append(edits, buttons);

  function trackEdits() {
    const current = values();
    const dirty = fields.some(([key]) => current[key] !== stored[key]);
    if (dirty) draftEdits.set(finding.id, {revision: review.revision, values: current});
    else draftEdits.delete(finding.id);
    const tooManyLines = current.instructions.replace(/\n$/, "").split("\n").length > 300;
    form.elements.instructions.setCustomValidity(tooManyLines ? "Use no more than 300 lines of instructions." : "");
    save.dataset.unavailable = String(!dirty);
    save.className = dirty ? "button-primary" : "button-secondary";
    approve.dataset.unavailable = String(dirty);
    exportButton.dataset.unavailable = String(!approved || dirty);
    edits.classList.toggle("unsaved", dirty);
    if (dirty) {
      edits.textContent = approved
        ? "Unsaved edits. Save this version and approve it again before exporting."
        : "Unsaved edits. Save the draft before approving it.";
    } else {
      edits.textContent = approved
        ? "This version is approved and ready to export."
        : "Review the draft and evidence, then approve this version to enable export.";
    }
    updateControls();
  }

  form.addEventListener("input", trackEdits);
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    if (draftEdits.has(finding.id)) changeFinding(finding, review, "draft", values());
  });
  trackEdits();
  return form;
}

function findingCard(finding) {
  const article = element("article", undefined, "finding");
  const review = state.reviews[finding.id];
  const opened = reviewOpened.has(finding.id) && review.status !== "rejected";
  const meta = element("div", undefined, "finding-meta");
  meta.append(
    element("p", findingTypes[finding.kind] ?? "Recurring pattern", "finding-type"),
    element("span", reviewLabels[review.status], `review-status review-status-${review.status}`),
  );
  article.append(
    meta,
    element("h3", finding.title),
    element("p", review.draft.description, "proposal-brief"),
    element("p", `Found in ${namedCount(finding.chat_count, "distinct chat")}.`, "finding-count"),
  );
  if (finding.keywords?.length) {
    const keywords = element("ul", undefined, "keyword-list");
    keywords.setAttribute("aria-label", "Shared terms");
    for (const keyword of finding.keywords) keywords.append(element("li", keyword));
    article.append(keywords);
  }
  const controls = element("div", undefined, "actions");
  const editor = element("div");
  editor.id = `review-editor-${finding.id}`;
  editor.hidden = !opened;
  if (review.status === "rejected") {
    const reopen = action("Reopen suggestion", "button-secondary", () => {
      changeFinding(finding, review, "restore");
    });
    reopen.id = `reopen-review-${finding.id}`;
    controls.append(reopen);
  } else {
    const toggle = element("button", opened ? "Close review" : "Review suggestion", opened ? "button-quiet" : "button-primary");
    toggle.type = "button";
    toggle.id = `toggle-review-${finding.id}`;
    toggle.dataset.reviewToggle = "";
    toggle.setAttribute("aria-expanded", String(opened));
    toggle.setAttribute("aria-controls", editor.id);
    toggle.addEventListener("click", () => {
      if (opened) reviewOpened.delete(finding.id);
      else reviewOpened.add(finding.id);
      render();
      $(opened ? toggle.id : `editor-heading-${finding.id}`)?.focus({preventScroll: true});
    });
    controls.append(toggle);
    if (!opened && draftEdits.has(finding.id)) controls.append(element("span", "Unsaved edits", "draft-hint unsaved"));
  }
  if (opened) editor.append(makeDraft(finding, review));
  article.append(controls, makeEvidence(finding), editor);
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
  } else {
    const messages = {
      pending: report.findings.length
        ? "No suggestions waiting for review."
        : "No recurring patterns reached the threshold in this scan.",
      approved: "No approved skills yet.",
      rejected: "No rejected suggestions.",
    };
    list.replaceChildren(element("p", messages[filter], "findings-empty"));
  }
  updateControls();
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
  $("scan-form").reset();
  updateFileSummary();
  setFilter("pending");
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
    const response = await mutate("/api/state", undefined, {method: "DELETE"});
    setState(response.status === 204 ? {report: null, reviews: {}} : await response.json());
    draftEdits.clear();
    evidenceOpened.clear();
    reviewOpened.clear();
    $("scan-form").reset();
    updateFileSummary();
    setFilter("pending");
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
