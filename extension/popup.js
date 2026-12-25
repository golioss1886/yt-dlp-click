const active = document.querySelector("#active");
const jobs = document.querySelector("#jobs");
const historyList = document.querySelector("#history");
const hint = document.querySelector("#hint");
const errorLine = document.querySelector("#error");
const timeFormat = new Intl.DateTimeFormat(uiLanguage, { hour: "2-digit", minute: "2-digit", hour12: false });
const dateFormat = new Intl.DateTimeFormat(uiLanguage, { month: "numeric", day: "numeric" });

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function folderName(path) {
  return path.split("/").filter(Boolean).at(-1) || "/";
}

function details(left, right) {
  const line = element("small", undefined, "details");
  line.append(element("span", left), element("span", right));
  return line;
}

function showError(message) {
  errorLine.textContent = message;
  errorLine.hidden = !message;
}

const showRecent = document.querySelector("#show-recent");
const showFailures = document.querySelector("#show-failures");
const retryAll = document.querySelector("#retry-all");
let pending = new Set();
let running = new Set();
const failureList = document.querySelector("#failures");
const failureDate = new Intl.DateTimeFormat(uiLanguage, { year: "numeric", month: "2-digit", day: "2-digit" });

function selectHistory(failed) {
  showRecent.setAttribute("aria-pressed", String(!failed));
  showFailures.setAttribute("aria-pressed", String(failed));
  document.querySelector("#recent").hidden = failed;
  document.querySelector("#import").hidden = failed;
  document.querySelector("#failed").hidden = !failed;
  retryAll.hidden = !failed || !failureList.querySelector(".retry");
}
showRecent.onclick = () => selectHistory(false);
showFailures.onclick = () => selectHistory(true);

async function retry(button, action, id) {
  button.disabled = true;
  showError("");
  try { await nativeAction({ action, id }); }
  catch (error) { showError(error.message); }
  finally { updateRetryButtons(); }
}

retryAll.onclick = () => retry(retryAll, "retryAll");

function updateRetryButtons() {
  retryAll.disabled = pending.size > 0;
  for (const row of failureList.children) {
    const id = row.dataset.id;
    const busy = pending.has(id);
    for (const button of row.querySelectorAll("button:not(.copy)")) button.disabled = busy;
    const retryButton = row.querySelector(".retry");
    if (retryButton) retryButton.textContent = t(!busy ? "retry" : running.has(id) ? "retryBusy" : "queued");
  }
}

function failureRow(file) {
  const row = element("li");
  row.dataset.id = file.id;
  const when = new Date(file.time);
  const stamp = failureDate.format(when) + " " + timeFormat.format(when);
  const metadata = details(folderName(file.folder), stamp);
  metadata.title = file.folder;
  const title = file.title || t("unknownTitle");
  const source = element(file.url ? "a" : "div", undefined, "source");
  source.append(element("strong", title));
  const actions = element("div", undefined, "failure-actions");
  if (file.url) {
    source.href = file.url;
    source.target = "_blank";
    source.rel = "noopener noreferrer";
    source.title = file.url;
    source.append(element("span", file.url, "source-url"));
    const again = element("button", t("retry"), "retry");
    again.onclick = () => retry(again, "retry", file.id);
    const change = element("button", t("relocate"));
    change.onclick = () => retry(change, "relocate", file.id);
    actions.append(again, change);
    const copy = element("button", t("copy"), "copy");
    copy.onclick = async () => {
      try {
        await navigator.clipboard.writeText(file.url);
        copy.textContent = t("copied");
        setTimeout(() => { copy.textContent = t("copy"); }, 1500);
      } catch {
        copy.textContent = t("copyHint");
      }
    };
    actions.append(copy);
  }
  const remove = element("button", t("remove"));
  remove.setAttribute("aria-label", t("removeFailure") + title);
  remove.onclick = async () => {
    remove.disabled = true;
    try { await nativeAction({ action: "removeFailure", id: file.id }); }
    catch (error) {
      remove.disabled = false;
      showError(error.message);
    }
  };
  actions.append(remove);
  row.append(metadata, source, element("p", file.message), actions);
  return row;
}

function renderFailures(items, hasNew) {
  document.querySelector("#failure-count").textContent = items.length;
  document.querySelector("#no-failures").hidden = items.length > 0;
  failureList.replaceChildren(...items.map(failureRow));
  retryAll.hidden = document.querySelector("#failed").hidden || !items.some((file) => file.url);
  updateRetryButtons();
  if (hasNew) {
    selectHistory(true);
    chrome.storage.local.set({ lastSeenFailureTime: items[0].time }).catch(() => {});
  }
}

let failuresChanged = false;
chrome.storage.onChanged.addListener((changes, area) => {
  if (area !== "local" || !changes.downloadFailures) return;
  failuresChanged = true;
  const { oldValue = [], newValue = [] } = changes.downloadFailures;
  renderFailures(newValue, newValue.length > 0 && !oldValue.some((item) => item.id === newValue[0].id));
});
chrome.storage.local.get({ downloadFailures: [], lastSeenFailureTime: 0 }).then(({ downloadFailures, lastSeenFailureTime }) => {
  if (!failuresChanged) renderFailures(downloadFailures, downloadFailures[0]?.time > lastSeenFailureTime);
}).catch((error) => showError(error.message));

function renderJobs(items) {
  active.hidden = !items.length;
  jobs.replaceChildren(...items.map((job) => {
    const row = element("li");
    const title = element("strong", job.title);
    title.title = job.title;
    const bar = element("progress");
    bar.max = 100;
    bar.setAttribute("aria-label", t("progress", job.title));
    let status = job.phase === "choosing" ? t("choosing") : t("preparing");
    if (job.phase === "loginRetry") status = t("retryStatus", job.browser);
    if (job.phase === "processing") status = t("processing");
    if (job.phase === "downloading") {
      status = t("downloading");
      if (job.percent !== null) {
        bar.value = job.percent;
        status = job.percent + "%";
      } else if (job.bytes > 0) {
        status = t("downloadSize", (job.bytes / 1048576).toFixed(1));
      }
    }
    row.append(title, bar, details(folderName(job.folder), status));
    return row;
  }));
}

async function nativeAction(request) {
  const reply = await chrome.runtime.sendMessage(request);
  if (!reply?.ok) throw new Error(reply?.error || t("noResponse"));
  return reply;
}

function recentRow(file) {
  const row = element("li");
  const play = element("button", undefined, "play");
  play.title = file.folder + t("player");
  play.setAttribute("aria-label", t("play") + file.title);
  const content = element("span");
  const date = new Date(file.finished);
  const when = (date.toDateString() === new Date().toDateString() ? t("today") : dateFormat.format(date)) + " " + timeFormat.format(date);
  content.append(element("strong", file.title), details(folderName(file.folder), when));
  play.append(element("span", undefined, "symbol"), content);
  play.onclick = async () => {
    play.disabled = true;
    showError("");
    try { await nativeAction({ action: "open", id: file.id }); }
    catch (error) { showError(error.message); }
    finally { play.disabled = false; }
  };
  row.append(play);
  return row;
}

function renderDuplicate(file) {
  document.querySelector("#duplicate").hidden = !file;
  if (!file) return;
  document.querySelector("#duplicate-title").textContent = t(file.byName ? "matchName" : "matchVideo", folderName(file.folder));
  const button = document.querySelector("#open-existing");
  button.textContent = t("playFile") + file.filename;
  button.title = file.folder;
  button.onclick = () => nativeAction({ action: "open", id: file.id }).catch((error) => showError(error.message));
}

let historyVersion = 0;
async function refreshHistory() {
  const version = ++historyVersion;
  try {
    const { files, duplicate } = await nativeAction({ action: "recent" });
    if (version !== historyVersion) return;
    historyList.replaceChildren(...files.map(recentRow));
    renderDuplicate(duplicate);
    hint.hidden = files.length > 0;
    hint.textContent = t("emptyRecent");
  } catch (error) {
    if (version !== historyVersion) return;
    hint.hidden = true;
    showError(error.message);
  }
}

document.querySelector("#settings").onclick = () => chrome.runtime.openOptionsPage();
document.querySelector("#import").onclick = async (event) => {
  const button = event.currentTarget;
  button.disabled = true;
  showError("");
  try { await nativeAction({ action: "import" }); }
  catch (error) { showError(error.message); }
  finally { button.disabled = false; }
};
const port = chrome.runtime.connect({ name: "downloads" });
port.onMessage.addListener((message) => {
  if (message.type === "jobs") {
    const wasBusy = pending.size > 0;
    pending = new Set(message.retrying);
    if (wasBusy || pending.size) {
      running = new Set(message.jobs.map((job) => job.id));
      updateRetryButtons();
    }
    renderJobs(message.jobs);
  }
  if (message.type === "historyChanged") refreshHistory();
  if (message.type === "error") showError(message.message);
});
port.onDisconnect.addListener(() => {
  renderJobs([]);
  showError(t("popupDisconnected"));
});
refreshHistory();
