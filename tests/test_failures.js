// Run with node --test tests/test_failures.js
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { join } = require("node:path");
const { test } = require("node:test");
const vm = require("node:vm");
const { randomUUID } = require("node:crypto");

const worker = readFileSync(join(__dirname, "../extension/background.js"), "utf8");
const menuItemId = JSON.stringify(["download", "/Volumes/ExampleNAS/videos", "課程"]);
const pageUrl = "https://www.youtube.com/watch?v=AbCdE_f-123&t=23";
const missing = "找不到原本的資料夾，請確認磁碟已連接並重新整理。";

function startWorker(storage, host, language = "zh-TW") {
  const event = { addListener() {} };
  const installed = { addListener(fn) { this.callback = fn; } };
  const local = {
    async get(defaults) {
      return Array.isArray(defaults) ? Object.fromEntries(defaults.map(key => [key, storage[key]])) : { ...defaults, ...storage };
    },
    async set(values) {
      await new Promise((resolve) => setImmediate(resolve));
      Object.assign(storage, values);
    }
  };
  const context = vm.createContext({
    URL, crypto: { randomUUID }, setTimeout, console,
    chrome: {
      i18n: { getUILanguage: () => language, getMessage: () => "yt-dlp-click" },
      action: { async setIcon() {}, async setTitle() {} },
      notifications: { onClicked: event, async create() {} },
      contextMenus: { onClicked: event },
      runtime: { onConnect: event, onMessage: event, onStartup: event, onInstalled: installed },
      storage: { local }
    }
  });
  context.importScripts = (file) => {
    vm.runInContext(readFileSync(join(__dirname, "../extension", file), "utf8"), context);
  };
  vm.runInContext(worker, context);
  context.progressIcon = () => ({});
  if (host) context.requestHost = host;
  return context;
}

test("menus, native requests and notifications follow Chrome UI language", async () => {
  for (const language of ["zh-TW", "zh-CN", "zh-Hant-HK", "en-US", "fr"]) {
    const chinese = language.startsWith("zh");
    const context = startWorker({}, null, language);
    const titles = [];
    const requests = [];
    Object.assign(context.chrome.contextMenus, {
      async removeAll() {},
      create(item, done) { titles.push(item.title); done(); }
    });
    context.chrome.runtime.connectNative = () => {
      let receive;
      return {
        onDisconnect: { addListener() {} },
        onMessage: { addListener(listener) { receive = listener; } },
        postMessage(request) {
          requests.push(request.language);
          receive({ ok: true, folders: [
            { path: "/Videos", name: "Videos", available: true, children: ["課程"] },
            { path: "/NAS", name: "NAS", available: false }
          ], saved: 1 });
        },
        disconnect() {}
      };
    };
    await context.refreshMenus();
    assert.equal(titles[2], chinese ? "下載到這裡" : "Download here");
    assert.equal(titles[3], "課程");
    assert.equal(titles[5], chinese ? "NAS（無法使用）" : "NAS (unavailable)");
    let title;
    context.chrome.notifications.create = async (options) => { title = options.title; };
    await context.handleClick({ menuItemId, pageUrl }, { title: "Demo" });
    assert.equal(title, chinese ? "yt-dlp-click · 下載完成" : "yt-dlp-click · Download complete");
    assert.deepEqual(requests, Array(2).fill(chinese ? "zh-TW" : "en"));
  }
});

async function unavailable() {
  throw new Error(missing);
}

test("early failures preserve separate titles, URLs and child folders across worker restarts", async () => {
  const storage = {};
  const first = startWorker(storage, unavailable);
  const other = "https://www.bilibili.com/video/BV1EXAMPLE00/?p=2";
  await Promise.all([
    assert.rejects(first.handleClick({ menuItemId, pageUrl }, { title: "第一支" }), /找不到原本/),
    assert.rejects(first.handleClick({ menuItemId, pageUrl: other }, { title: "第二支" }), /找不到原本/)
  ]);
  assert.equal(storage.downloadFailures.length, 2);
  const byUrl = new Map(storage.downloadFailures.map((item) => [item.url, item]));
  assert.equal(byUrl.get(pageUrl).title, "第一支");
  assert.equal(byUrl.get(other).title, "第二支");
  assert.equal(byUrl.get(other).folder, "/Volumes/ExampleNAS/videos/課程");
  assert.equal(byUrl.get(other).message, missing);
  const next = startWorker(storage, async (request, emit) => {
    emit({ event: "title", title: "正式片名" });
    throw new Error("HTTP 403");
  });
  await assert.rejects(next.handleClick({ menuItemId, pageUrl }, { title: "網頁標題" }), /403/);
  assert.equal(storage.downloadFailures.length, 3);
  assert.equal(storage.downloadFailures[0].title, "正式片名");
  next.requestHost = async (request, emit) => {
    emit({ event: "metadata", title: "提早取得的片名" });
    throw new Error(missing);
  };
  await assert.rejects(next.handleClick({ menuItemId, pageUrl }, { title: "分頁標題" }), /找不到原本/);
  assert.equal(storage.downloadFailures[0].title, "提早取得的片名");
});

test("link failures use the matched video instead of the listing's title", async () => {
  const storage = {};
  const context = startWorker(storage, unavailable);
  const listing = "https://www.youtube.com/";
  context.location = { href: listing };
  context.document = { links: [
    { href: listing, title: "首頁" },
    { href: pageUrl, innerText: "12:34", getAttribute: () => "", querySelector: () => null },
    { href: pageUrl, title: "連結的片名" }
  ] };
  context.chrome.scripting = { executeScript: async ({ func, args }) => [{ result: func(...args) }] };
  const info = { menuItemId, pageUrl: listing, linkUrl: pageUrl };
  const tab = { id: 9, title: "YouTube" };
  await assert.rejects(context.handleClick(info, tab), /找不到原本/);
  assert.equal(storage.downloadFailures[0].title, "連結的片名");
  assert.equal(storage.downloadFailures[0].url, pageUrl);
  context.chrome.scripting.executeScript = async () => { throw new Error("Tab closed"); };
  await assert.rejects(context.handleClick(info, tab), /找不到原本/);
  assert.equal(storage.downloadFailures[0].title, "");
  assert.equal(storage.downloadFailures[0].url, pageUrl);
});

test("success, duplicates and cancellations are excluded, retention is bounded", async () => {
  const storage = {};
  const context = startWorker(storage, unavailable);
  for (const result of [{ saved: 1, skipped: 0 }, { saved: 0, skipped: 1 }, { cancelled: true }]) {
    context.requestHost = async () => result;
    await context.handleClick({ menuItemId, pageUrl }, { title: "影片" });
  }
  assert.equal(storage.downloadFailures, undefined);
  storage.downloadFailures = Array.from({ length: 100 }, (_, i) => ({ id: i, time: 100 - i }));
  context.requestHost = unavailable;
  await assert.rejects(context.handleClick({ menuItemId, pageUrl }, { title: "新影片" }), /找不到原本/);
  assert.equal(storage.downloadFailures.length, 100);
  assert.equal(storage.downloadFailures.at(-1).id, 98);
});

function failedFile(id) {
  return { id, time: 1, folder: "/Volumes/ExampleNAS/videos/課程/01", title: "課程 " + id,
    url: pageUrl, message: missing };
}

test("retry reuses stored URL and destination with fresh preferences and updates the same record", async () => {
  const file = failedFile("a");
  const storage = { downloadFailures: [file], ageCookieBrowser: "edge", botCookieBrowser: "chrome" };
  const context = startWorker(storage, async (request) => {
    assert.equal(request.action, "retry");
    assert.equal(request.folder, file.folder);
    assert.equal(request.url, pageUrl);
    assert.equal(request.ageCookieBrowser, "edge");
    assert.equal(request.botCookieBrowser, "chrome");
    throw new Error("HTTP 403");
  });
  await context.retryFailures({ action: "retry", id: "a", url: "https://example.org", folder: "/wrong" });
  assert.equal(storage.downloadFailures.length, 1);
  const updated = storage.downloadFailures[0];
  assert.equal(updated.id, file.id);
  assert.equal(updated.title, file.title);
  assert.equal(updated.message, "HTTP 403");
  assert.ok(updated.time > 1);
  context.requestHost = async () => ({ skipped: 1, saved: 0 });
  await context.retryFailures({ action: "retry", id: "a" });
  assert.equal(storage.downloadFailures.length, 0);
});

test("changing folders keeps the original on cancellation and records a new destination on failure", async () => {
  const original = failedFile("a");
  const storage = { downloadFailures: [original] };
  const context = startWorker(storage, async () => ({ cancelled: true }));
  const request = { action: "relocate", id: "a" };
  await context.retryFailures(request);
  assert.equal(storage.downloadFailures[0], original);
  context.requestHost = async (req, emit) => {
    assert.equal(req.action, "relocate");
    emit({ event: "destination", folder: "/other" });
    throw new Error("offline");
  };
  await context.retryFailures(request);
  assert.equal(storage.downloadFailures[0].folder, "/other");
  assert.equal(storage.downloadFailures.length, 1);
});

test("retry all reserves entries, skips missing URLs and continues in order after a failure", async () => {
  const storage = { downloadFailures: [failedFile("a"), failedFile("b"), { ...failedFile("c"), url: "" }] };
  storage.downloadFailures[1].url = "https://example.org/video";
  const calls = [];
  let release;
  const blocked = new Promise(resolve => { release = resolve; });
  const context = startWorker(storage, async (req) => {
    calls.push(req.url);
    if (req.url === pageUrl) {
      await blocked;
      throw new Error("offline");
    }
    return { saved: 1, skipped: 0 };
  });
  const batch = context.retryFailures({ action: "retryAll" });
  await new Promise(resolve => setImmediate(resolve));
  await context.retryFailures({ action: "retry", id: "b" });
  assert.deepEqual(calls, [pageUrl]);
  release();
  await batch;
  assert.deepEqual(calls, [pageUrl, "https://example.org/video"]);
  assert.equal(storage.downloadFailures.length, 2);
  assert.equal(storage.downloadFailures[0].message, "offline");
  assert.equal(storage.downloadFailures[1].id, "c");
});

test("only the first installation opens Settings", () => {
  const context = startWorker({}, null);
  let opened = 0;
  context.refreshMenus = async () => {};
  context.chrome.runtime.openOptionsPage = async () => { opened++; };
  for (const reason of ["install", "update", "chrome_update"]) {
    context.chrome.runtime.onInstalled.callback({ reason });
    assert.equal(opened, 1);
  }
});
