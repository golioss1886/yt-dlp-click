importScripts("i18n.js");

const HOST = "local.yt_dlp_click";
const CONTEXTS = ["page", "link", "video", "audio", "frame", "image", "selection"];
const ROOT = "yt-dlp-click";
const FAILURE_LIMIT = 100;
const setupHint = t("setupHint");

// A native port keeps the service worker alive while the picker or yt-dlp is open.
function requestHost(request, onEvent) {
  return new Promise((resolve, reject) => {
    const port = chrome.runtime.connectNative(HOST);
    let received = false;
    port.onDisconnect.addListener(() => {
      const detail = chrome.runtime.lastError?.message;
      if (!received) reject(new Error(detail ? setupHint + " " + detail : t("disconnected")));
    });
    port.onMessage.addListener((reply) => {
      if (reply.event) {
        onEvent?.(reply);
        return;
      }
      received = true;
      if (reply.ok) resolve(reply);
      else reject(new Error(reply.error || t("hostError")));
      port.disconnect();
    });
    port.postMessage({ ...request, language: uiLanguage });
  });
}

function createMenu(id, title, parentId, extra = {}) {
  const item = { id, title, contexts: CONTEXTS, documentUrlPatterns: ["http://*/*", "https://*/*"], ...extra };
  if (parentId) item.parentId = parentId;
  return new Promise((resolve, reject) => chrome.contextMenus.create(item, () => {
    const error = chrome.runtime.lastError;
    if (error) reject(new Error(error.message));
    else resolve();
  }));
}

function menuTitle(text) {
  return text.replaceAll("%s", "％s").replaceAll("&", "&&");
}

async function rebuild() {
  let state, failure;
  try {
    state = await requestHost({ action: "list" });
  } catch (error) {
    failure = error;
  }
  await chrome.contextMenus.removeAll();
  await createMenu(ROOT, "yt-dlp-click", null);
  const folders = state?.folders || [];
  for (const folder of folders) {
    const group = JSON.stringify(["root", folder.path]);
    const duplicate = folders.some((other) => other.path !== folder.path && other.name === folder.name);
    const label = menuTitle(duplicate ? folder.path : folder.name);
    await createMenu(group, folder.available ? label : label + t("unavailable"), ROOT, { enabled: folder.available });
    if (!folder.available) continue;
    const id = (action, child = "") => JSON.stringify([action, folder.path, child]);
    await createMenu(id("download"), t("downloadHere"), group);
    for (const child of folder.children) {
      await createMenu(id("download", child), menuTitle(child), group);
    }
    await createMenu(id("browse"), t("browse"), group);
  }
  await createMenu("settings", folders.length ? t("manage") : t("setup"), ROOT);
  if (failure) throw failure;
  return state;
}

// Chrome persists menu items across worker restarts. Serialize concurrent rebuilds.
let menuQueue = Promise.resolve();
function refreshMenus() {
  menuQueue = menuQueue.catch(() => {}).then(rebuild);
  return menuQueue;
}

function notify(title, message) {
  chrome.notifications.create({ type: "basic", iconUrl: "icons/128.png", title, message }).catch(console.warn);
}

const jobs = new Map();
const retrying = new Set();
const popups = new Set();
const idleTitle = chrome.i18n.getMessage("toolbarTitle");
let iconState;

function progressIcon(percent) {
  const images = {};
  for (const size of [16, 32]) {
    const ctx = new OffscreenCanvas(size, size).getContext("2d");
    ctx.scale(size / 16, size / 16);
    ctx.fillStyle = "#20553f";
    ctx.beginPath();
    ctx.roundRect(0, 0, 16, 16, 3);
    ctx.fill();
    ctx.strokeStyle = "#f4ffe8";
    ctx.lineWidth = 1.6;
    ctx.beginPath();
    ctx.moveTo(8, 2);
    ctx.lineTo(8, 9);
    ctx.moveTo(4.5, 5.8);
    ctx.lineTo(8, 9.2);
    ctx.lineTo(11.5, 5.8);
    ctx.stroke();
    ctx.fillStyle = "#728578";
    ctx.fillRect(1, 11, 14, 4);
    ctx.fillStyle = "#caff80";
    if (percent === null) {
      for (const x of [2, 7, 12]) ctx.fillRect(x, 12, 2, 2);
    } else {
      ctx.fillRect(1, 11, Math.round(14 * percent / 100), 4);
    }
    images[size] = ctx.getImageData(0, 0, size, size);
  }
  return images;
}

function updateToolbar() {
  const current = [...jobs.values()].at(-1);
  const percent = current?.phase === "downloading" ? current.percent : null;
  const state = current ? [jobs.size, current.phase, percent].join("/") : "idle";
  if (iconState === state) return;
  iconState = state;
  const options = current ? { imageData: progressIcon(percent) } : { path: { 16: "icons/16.png", 32: "icons/32.png" } };
  chrome.action.setIcon(options).catch(console.warn);
  let title = idleTitle;
  if (current) {
    const phase = t(current.phase);
    title = t("activeCount", jobs.size) + " · " + (percent === null ? phase : percent + "%");
  }
  chrome.action.setTitle({ title }).catch(console.warn);
}

function broadcast(message) {
  for (const port of popups) {
    try { port.postMessage(message); } catch { popups.delete(port); }
  }
}

function publishJobs() {
  updateToolbar();
  broadcast({ type: "jobs", jobs: [...jobs.values()], retrying: [...retrying] });
}

chrome.runtime.onConnect.addListener((port) => {
  if (port.name !== "downloads" || port.sender?.url !== chrome.runtime.getURL("popup.html")) return;
  popups.add(port);
  port.onDisconnect.addListener(() => popups.delete(port));
  port.postMessage({ type: "jobs", jobs: [...jobs.values()], retrying: [...retrying] });
});
updateToolbar();

function httpUrl(value) {
  try {
    const url = new URL(value);
    return ["https:", "http:"].includes(url.protocol) ? url : null;
  } catch { return null; }
}

function youtubeVideoPage(url) {
  if (!url || !/^(?:(?:www|m|music)\.)?youtube\.com$|^(?:www\.)?youtube-nocookie\.com$/.test(url.hostname)) return false;
  if (url.pathname === "/watch") return /^[\w-]{11}$/.test(url.searchParams.get("v") || "");
  return /^\/(?:shorts|live|embed|v)\/[\w-]{11}\/?$/.test(url.pathname);
}

function targetUrl(info) {
  const link = httpUrl(info.linkUrl);
  const media = ["video", "audio"].includes(info.mediaType) ? httpUrl(info.srcUrl) : null;
  const frame = httpUrl(info.frameUrl);
  const page = httpUrl(info.pageUrl);
  const target = link || media || frame || page;
  const guidelines = target && /(^|\.)youtube\.com$/.test(target.hostname) && /^\/t\/community_guidelines\/?$/.test(target.pathname);
  if (guidelines || (!link && media && /(^|\.)googlevideo\.com$/.test(media.hostname))) {
    const video = [frame, page].find(youtubeVideoPage);
    if (video) return video.href;
    if (guidelines) throw new Error(t("guidelines"));
  }
  return target?.href;
}

// Runs only in the frame where the user chose a download. A listing page's
// title describes the whole page, so look up the selected link by its URL.
function readSourceTitle(url) {
  if (location.href === url) return document.title;
  let label = "";
  let text = "";
  for (const link of document.links) {
    if (link.href !== url) continue;
    const title = link.title?.trim();
    if (title) return title;
    label ||= link.getAttribute("aria-label")?.trim() || link.querySelector("img")?.alt?.trim();
    const candidate = link.innerText?.trim();
    if (candidate && !/^\d+(?::\d\d)+$/.test(candidate)) text ||= candidate;
  }
  return label || text;
}

async function sourceTitle(info, tab, url) {
  const pageTitle = tab?.title?.trim() || "";
  if (url === info.pageUrl && pageTitle) return pageTitle;
  if (!info.linkUrl && !info.frameId && url === info.srcUrl && pageTitle) return pageTitle;
  if (!url || tab?.id == null) return "";
  try {
    const lookup = chrome.scripting.executeScript({
      target: { tabId: tab.id, frameIds: [info.frameId ?? 0] },
      injectImmediately: true,
      func: readSourceTitle,
      args: [url]
    });
    // A stalled renderer must not prevent the URL and error from being saved.
    const [frame] = await Promise.race([lookup, new Promise((resolve) => setTimeout(() => resolve([]), 1500))]);
    return frame?.result?.trim() || "";
  } catch {
    // The tab may already be closed, or the player may be in a cross-origin frame.
    return "";
  }
}

function historyUrl(value) {
  const url = httpUrl(value);
  if (!url) return "";
  url.username = "";
  url.password = "";
  return url.href;
}

// Only the worker updates this list. Concurrent failures and removals must
// each see the result of the preceding read-modify-write.
let failureQueue = Promise.resolve();
function updateFailures(change) {
  failureQueue = failureQueue.catch(() => {}).then(async () => {
    const { downloadFailures } = await chrome.storage.local.get({ downloadFailures: [] });
    await chrome.storage.local.set({ downloadFailures: change(downloadFailures).slice(0, FAILURE_LIMIT) });
  });
  return failureQueue;
}

async function handleClick(info, tab) {
  if (info.menuItemId === "settings") return chrome.runtime.openOptionsPage();
  if (!String(info.menuItemId).startsWith("[")) return;
  const [action, root, child] = JSON.parse(info.menuItemId);
  if (action !== "download" && action !== "browse") return;
  const folder = child ? root.replace(/\/$/, "") + "/" + child : root;
  return runDownload({ action, root, child }, folder, info, tab);
}

async function runDownload(destination, folder, info, tab, previous) {
  const id = previous?.id ?? crypto.randomUUID();
  const choosing = ["browse", "relocate"].includes(destination.action);
  const job = { id, folder, phase: choosing ? "choosing" : "preparing", percent: null, bytes: 0 };
  let url;
  let fallbackTitle = "";
  let videoTitle = "";
  let announced = false;
  try {
    url = previous?.url ?? targetUrl(info);
    if (!url) throw new Error(t("noUrl"));
    fallbackTitle = previous ? previous.title : sourceTitle(info, tab, url);
    job.title = previous?.title || new URL(url).hostname;
    jobs.set(id, job);
    publishJobs();
    const { ageCookieBrowser, botCookieBrowser } = await chrome.storage.local.get(["ageCookieBrowser", "botCookieBrowser"]).catch(() => ({}));
    const result = await requestHost({ ...destination, url, track: true, ageCookieBrowser, botCookieBrowser }, (event) => {
      switch (event.event) {
        case "destination":
        case "started":
          Object.assign(job, { folder: event.folder, phase: "preparing" });
          break;
        case "metadata":
        case "title":
          if (event.event === "title" && !announced) {
            notify(t("started"), job.folder);
            announced = true;
          }
          videoTitle = event.title?.trim() || videoTitle;
          Object.assign(job, { title: videoTitle || job.title, phase: "preparing", percent: null, bytes: 0 });
          break;
        case "ageRetry":
        case "botRetry":
          Object.assign(job, { phase: "loginRetry", browser: event.browser, percent: null, bytes: 0 });
          notify(event.event === "botRetry" ? t("botPrompt") : t("agePrompt"),
            t("retryNotice", event.browser));
          break;
        case "duplicate": {
          const title = event.byName ? t("nameExists") : t("videoExists");
          broadcast({ type: "historyChanged" });
          chrome.notifications.create("existing:" + event.id, {
            type: "basic", iconUrl: "icons/128.png", title,
            message: event.filename + t("clickPlay"), contextMessage: event.folder
          }).catch(console.warn);
          return;
        }
        case "progress":
          Object.assign(job, { phase: event.phase, percent: event.percent, bytes: event.bytes });
          break;
        case "saved":
          broadcast({ type: "historyChanged" });
          return;
        default:
          return;
      }
      publishJobs();
    });
    if (!result.cancelled && result.saved === 0 && result.skipped === 0) {
      throw new Error(t("noOutput"));
    }
    if (!result.cancelled && (!result.skipped || result.saved)) notify(t("finished"), result.folder);
    return result;
  } catch (error) {
    const message = error.message.replace(/https?:\/\/\S+/gi, (value) => httpUrl(value)?.hostname || t("url"));
    const time = Date.now();
    const title = videoTitle || (await fallbackTitle) || "";
    const failure = {
      id, time, message, folder: job.folder,
      title: title.slice(0, 1000),
      url: historyUrl(url || info.linkUrl || info.pageUrl)
    };
    await updateFailures((items) => [failure, ...items.filter((item) => item.id !== id)].sort((a, b) => b.time - a.time))
      .catch(() => { throw new Error(message + t("saveFailed")); });
    throw error;
  } finally {
    jobs.delete(id);
    publishJobs();
  }
}

// Reserve the whole batch before the first transfer. A native port keeps the
// worker alive even when the popup closes to show the macOS folder picker.
async function retryFailures(request) {
  await failureQueue.catch(() => {});
  const { downloadFailures } = await chrome.storage.local.get({ downloadFailures: [] });
  const all = request.action === "retryAll";
  const batch = downloadFailures.filter((file) =>
    (all || file.id === request.id) && httpUrl(file.url) && !retrying.has(file.id));
  if (!batch.length) return;
  for (const file of batch) retrying.add(file.id);
  publishJobs();
  let failed = 0;
  for (const file of batch) {
    try {
      const destination = request.action === "relocate"
        ? { action: "relocate" } : { action: "retry", folder: file.folder };
      const result = await runDownload(destination, file.folder, null, null, file);
      if (!result.cancelled) {
        await updateFailures((items) => items.filter((item) => item.id !== file.id));
      }
    } catch (error) {
      failed++;
      if (!all) notify(t("failed"), error.message);
    } finally {
      retrying.delete(file.id);
      publishJobs();
    }
  }
  if (all) notify(t("batchComplete"), t("batchResult", batch.length, failed));
}

chrome.contextMenus.onClicked.addListener((info, tab) => {
  handleClick(info, tab).catch((error) => notify(t("failed"), error.message));
});
chrome.notifications.onClicked.addListener((notificationId) => {
  const match = /^existing:(\d+)$/.exec(notificationId);
  if (!match) return;
  requestHost({ action: "open", id: Number(match[1]) }).catch((error) => notify(t("openFailed"), error.message));
  chrome.notifications.clear(notificationId);
});
chrome.runtime.onInstalled.addListener(({ reason }) => {
  refreshMenus().catch(console.warn);
  if (reason === "install") chrome.runtime.openOptionsPage().catch(console.warn);
});
chrome.runtime.onStartup.addListener(() => refreshMenus().catch(console.warn));

chrome.runtime.onMessage.addListener((request, sender, respond) => {
  if (sender.url === chrome.runtime.getURL("popup.html") &&
      ["retry", "retryAll", "relocate"].includes(request.action)) {
    retryFailures(request).then(() => respond({ ok: true }),
      (error) => respond({ ok: false, error: error.message }));
    return true;
  }
  if (sender.url === chrome.runtime.getURL("popup.html") && request.action === "removeFailure") {
    if (retrying.has(request.id)) {
      respond({ ok: false, error: t("retryBusy") });
      return;
    }
    updateFailures((items) => items.filter((item) => item.id !== request.id))
      .then(() => respond({ ok: true }), () => respond({ ok: false, error: t("removeFailed") }));
    return true;
  }
  if (sender.url === chrome.runtime.getURL("popup.html") && ["recent", "open", "import"].includes(request.action)) {
    requestHost(request).then((reply) => {
      if (request.action === "import") broadcast({ type: "historyChanged" });
      respond(reply);
    }, (error) => {
      if (request.action === "import") notify(t("importFailed"), error.message);
      respond({ ok: false, error: error.message });
    });
    return true;
  }
  if (sender.url !== chrome.runtime.getURL("options.html")) return;
  async function handleSettings() {
    if (request.action === "add" || request.action === "remove") {
      await requestHost(request);
    } else if (request.action !== "list") {
      throw new Error(t("unknown"));
    }
    return refreshMenus();
  }
  handleSettings().then(respond, (error) => respond({ ok: false, error: error.message }));
  return true;
});
