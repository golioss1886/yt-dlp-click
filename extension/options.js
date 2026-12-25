const list = document.querySelector("#folders");
const empty = document.querySelector("#empty");
const statusLine = document.querySelector("#status");
const add = document.querySelector("#add");
const refresh = document.querySelector("#refresh");
const loginStatus = document.querySelector("#login-status");
const browsers = { "": t("off"), chrome: "Google Chrome", edge: "Microsoft Edge", firefox: "Firefox", safari: "Safari", brave: "Brave" };

async function configureBrowser(select, key) {
  for (const [value, name] of Object.entries(browsers)) select.add(new Option(name, value));
  let savedBrowser;
  try {
    const settings = await chrome.storage.local.get({ [key]: "" });
    select.value = settings[key];
    if (select.selectedIndex < 0) select.value = "";
    savedBrowser = select.value;
    select.disabled = false;
  } catch {
    loginStatus.textContent = t("loadFailed");
    return;
  }
  select.onchange = async () => {
    select.disabled = true;
    const label = select.labels[0].textContent;
    try {
      await chrome.storage.local.set({ [key]: select.value });
      savedBrowser = select.value;
      loginStatus.textContent = savedBrowser ? t("retryOn", label, browsers[savedBrowser]) : t("retryOff", label);
    } catch {
      select.value = savedBrowser;
      loginStatus.textContent = t("saveSettingsFailed");
    } finally {
      select.disabled = false;
    }
  };
}
configureBrowser(document.querySelector("#age-browser"), "ageCookieBrowser");
configureBrowser(document.querySelector("#bot-browser"), "botCookieBrowser");

function render(folders) {
  list.replaceChildren();
  empty.hidden = folders.length !== 0;
  for (const folder of folders) {
    const row = document.createElement("li");
    const info = document.createElement("div");
    const name = document.createElement("strong");
    name.textContent = folder.name;
    const path = document.createElement("small");
    path.textContent = folder.path + (folder.available ? "" : t("inaccessible"));
    const remove = document.createElement("button");
    remove.textContent = t("remove");
    remove.title = t("removeFolder");
    remove.setAttribute("aria-label", t("removeFromMenu", folder.name));
    remove.onclick = () => run({ action: "remove", root: folder.path });
    info.append(name, path);
    row.append(info, remove);
    list.append(row);
  }
}

async function run(request) {
  document.querySelectorAll("button").forEach((button) => { button.disabled = true; });
  statusLine.dataset.error = "false";
  statusLine.textContent = request.action === "add" ? t("chooseFolder") : t("updating");
  try {
    const reply = await chrome.runtime.sendMessage(request);
    if (!reply?.ok) throw new Error(reply?.error || t("foldersError"));
    render(reply.folders);
    statusLine.dataset.error = String(!reply.binary);
    statusLine.textContent = reply.binary ? t("localBinary") + reply.binary : t("noBinary");
  } catch (error) {
    statusLine.dataset.error = "true";
    statusLine.textContent = error.message;
  } finally {
    document.querySelectorAll("button").forEach((button) => { button.disabled = false; });
  }
}

add.onclick = () => run({ action: "add" });
refresh.onclick = () => run({ action: "list" });
run({ action: "list" });
