const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { join } = require("node:path");
const { test } = require("node:test");
const vm = require("node:vm");

const read = (name) => readFileSync(join(__dirname, "../extension", name), "utf8");

test("both pages translate their text and accessible labels before running page scripts", () => {
  for (const name of ["popup", "options"]) {
    const page = read(name + ".html");
    const scripts = [...page.matchAll(/<script src="([^"]+)" defer/g)].map(m => m[1]);
    assert.deepEqual(scripts, ["i18n.js", name + ".js"]);
    for (const language of ["zh-TW", "zh-CN", "en-GB", "ja"]) {
      const zh = language.startsWith("zh");
      const nodes = [...page.matchAll(/data-i18n(-aria)?="([^"]+)"/g)].map(([, aria, key]) => ({
        dataset: aria ? { i18nAria: key } : { i18n: key },
        setAttribute(attr, value) { this[attr] = value; }
      }));
      const document = {
        documentElement: {},
        querySelectorAll(selector) {
          return nodes.filter(node => selector === "[data-i18n]" ? node.dataset.i18n : node.dataset.i18nAria);
        }
      };
      const context = vm.createContext({ document, chrome: { i18n: { getUILanguage: () => language } } });
      vm.runInContext(read("i18n.js"), context);
      assert.equal(document.documentElement.lang, zh ? "zh-TW" : "en");
      assert.ok(nodes.length > 5);
      for (const node of nodes) {
        const text = node.textContent || node["aria-label"];
        assert.ok(text);
        assert.equal(/[一-鿿]/u.test(text), zh, text);
      }
      assert.equal(context.t("progress", "$& {1}"), zh ? "$& {1} 的下載進度" : "Download progress for $& {1}");
      for (const file of [name + ".js", "background.js"]) {
        for (const [, key] of read(file).matchAll(/\bt\("([a-zA-Z]+)"/g)) {
          assert.ok(context.t(key), key);
        }
      }
    }
  }
});

test("localized manifest entries exist for both Chinese locales and the English fallback", () => {
  const manifest = JSON.parse(read("manifest.json"));
  assert.equal(manifest.default_locale, "en");
  for (const locale of ["en", "zh_TW", "zh_CN"]) {
    const catalog = JSON.parse(read(`_locales/${locale}/messages.json`));
    for (const token of [manifest.description, manifest.action.default_title]) {
      const key = token.match(/^__MSG_(.+)__$/)[1];
      assert.ok(catalog[key].message);
    }
  }
});

test("setup guides a first install, an offline drive and a ready installation", async () => {
  const nodes = new Map();
  const document = {
    documentElement: {},
    querySelectorAll: () => [],
    createElement: () => ({ dataset: {}, setAttribute() {}, append() {} }),
    querySelector(selector) {
      if (!nodes.has(selector)) nodes.set(selector, {
        dataset: {}, append() {}, add() {}, replaceChildren() {},
        querySelector: (child) => document.querySelector(child)
      });
      return nodes.get(selector);
    }
  };
  const version = JSON.parse(read("manifest.json")).version;
  let state = { ok: true, folders: [], binary: "/bin/yt-dlp", python: "3.12", deno: "/bin/deno", ffmpeg: "/bin/ffmpeg" };
  const chrome = {
    runtime: { getManifest: () => ({ version }), sendMessage: async () => state },
    i18n: { getUILanguage: () => "en-US" },
    storage: { local: { get: async () => ({}) } }
  };
  const context = vm.createContext({ document, chrome, Option: class {} });
  vm.runInContext(read("i18n.js"), context);
  vm.runInContext(read("options.js"), context);
  const refresh = () => context.run({ action: "list" });
  const step = () => document.querySelector("#next-step").textContent;
  await refresh();
  assert.match(step(), /install.command/);
  state.helperVersion = version;
  await refresh();
  assert.match(step(), /Add folder/);
  state.folders = [{ name: "NAS", path: "/Volumes/Example", available: false }];
  await refresh();
  assert.match(step(), /Reconnect/);
  state.folders[0].available = true;
  await refresh();
  assert.match(step(), /Right-click/);
  assert.equal(document.querySelector("details").open, false);
  state.deno = null;
  await refresh();
  assert.match(step(), /Deno/);
  assert.equal(document.querySelector("details").open, true);
  state.ffmpeg = null;
  await refresh();
  assert.match(step(), /ffmpeg/);
  assert.equal(document.querySelector("details").open, true);
  state = { ok: false, error: "No connection" };
  await refresh();
  assert.match(step(), /install.command/);
});
