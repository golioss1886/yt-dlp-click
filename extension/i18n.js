// Use Chrome's UI language, independently of website language preferences.
// Both Chinese Chrome locales share one Traditional Chinese translation.
const isChinese = /^zh(?:[-_]|$)/i.test(chrome.i18n.getUILanguage());
const uiLanguage = isChinese ? "zh-TW" : "en";

const messages = {
  retry: ["Retry", "重新下載"],
  relocate: ["Change folder…", "更換資料夾…"],
  retryAll: ["Retry all", "全部重試"],
  retryBusy: ["Retrying…", "重試中…"],
  queued: ["Queued", "排隊中"],
  batchComplete: ["yt-dlp-click · Retries complete", "yt-dlp-click · 重試完成"],
  batchResult: ["{0} attempted · {1} failed", "已重試 {0} 筆，失敗 {1} 筆"],
  settingsTitle: ["Settings · yt-dlp-click", "設定 · yt-dlp-click"],
  foldersTitle: ["Download folders", "下載資料夾"],
  foldersIntro: ["Add folders to Chrome’s context menu. Choose a subfolder directly or select “Browse subfolders…” to go deeper.", "把常用資料夾加入 Chrome 右鍵選單。下載時可以直接選子資料夾，也可以點「瀏覽子資料夾…」選更深的位置。"],
  addFolder: ["＋ Add folder", "＋ 新增資料夾"],
  refresh: ["Refresh", "重新整理"],
  folderList: ["Configured folders", "已設定的下載資料夾"],
  noFolders: ["No download folders yet. Click “Add folder” to choose one.", "還沒有下載資料夾。點「新增資料夾」選擇第一個目的地。"],
  connecting: ["Connecting to the local helper…", "正在連接本機程式…"],
  loginTitle: ["YouTube sign-in", "YouTube 登入驗證"],
  loginIntro: ["When YouTube asks for verification, yt-dlp can retry once with cookies from the selected browser. Choose a browser where you’re signed in and can play the video.", "遇到下列提示時，本機 yt-dlp 會用所選瀏覽器的登入 Cookie 重試一次。請選擇已登入 YouTube 且能播放影片的瀏覽器。"],
  age: ["Age verification", "年齡驗證"],
  bot: ["Bot check", "真人驗證"],
  popupTitle: ["Downloads and recent videos · yt-dlp-click", "下載與近期影片 · yt-dlp-click"],
  settings: ["Settings", "設定"],
  downloading: ["Downloading", "下載中"],
  history: ["Download history", "下載紀錄"],
  recent: ["Recent", "近期影片"],
  failures: ["Failures", "失敗紀錄"],
  importFile: ["Add existing file…", "加入舊影片…"],
  loading: ["Loading…", "讀取中…"],
  noFailures: ["No failed downloads.", "目前沒有失敗紀錄。"],
  setupHint: ["Can’t connect to the local helper. Run install.command in the project folder, then click Refresh.", "無法連上本機程式。請執行專案裡的 install.command，再按重新整理。"],
  disconnected: ["The local helper disconnected.", "本機程式已中斷連線。"],
  hostError: ["The local helper couldn’t complete the request.", "本機程式無法完成操作。"],
  unavailable: [" (unavailable)", "（無法使用）"],
  downloadHere: ["Download here", "下載到這裡"],
  browse: ["Browse subfolders…", "瀏覽子資料夾…"],
  manage: ["Manage folders…", "管理資料夾…"],
  setup: ["Set up download folders…", "設定下載資料夾…"],
  choosing: ["Choosing a folder", "選擇資料夾中"],
  preparing: ["Preparing", "準備中"],
  processing: ["Processing media", "處理影音中"],
  guidelines: ["This link opens YouTube’s Community Guidelines. Right-click the video page and choose a folder.", "這是 YouTube 社群規範連結。請在影片播放頁按右鍵，再選下載資料夾。"],
  noUrl: ["No download URL found for this item.", "這個項目沒有可下載的網頁網址。"],
  started: ["yt-dlp-click · Download started", "yt-dlp-click · 開始下載"],
  botPrompt: ["yt-dlp-click · YouTube requested a bot check", "yt-dlp-click · YouTube 要求真人驗證"],
  agePrompt: ["yt-dlp-click · YouTube requested age verification", "yt-dlp-click · YouTube 要求確認年齡"],
  nameExists: ["Skipped a matching filename in this folder", "資料夾裡已有相符檔名，已略過"],
  videoExists: ["Skipped a video already in this folder", "這個資料夾已有這支影片，已略過"],
  clickPlay: [" (Click to play)", "（點此播放）"],
  noOutput: ["yt-dlp finished without saving a video. Try downloading from the video page.", "yt-dlp 已結束，但沒有回報任何已儲存的影片。請確認下載的是影片播放頁。"],
  finished: ["yt-dlp-click · Download complete", "yt-dlp-click · 下載完成"],
  url: ["URL", "網址"],
  saveFailed: [" (Couldn’t save this failure)", "（無法儲存這筆失敗紀錄）"],
  failed: ["yt-dlp-click · Download failed", "yt-dlp-click · 下載失敗"],
  openFailed: ["Can’t open video", "無法開啟影片"],
  removeFailed: ["Couldn’t remove this failure.", "無法移除這筆失敗紀錄。"],
  importFailed: ["yt-dlp-click · Couldn’t add the file", "yt-dlp-click · 加入舊影片失敗"],
  unknown: ["Unknown action.", "無法辨識這個操作。"],
  off: ["Off (default)", "關閉（預設）"],
  loadFailed: ["Can’t read sign-in preferences. Reopen Settings.", "無法讀取登入設定，請重新開啟設定頁。"],
  saveSettingsFailed: ["Couldn’t save changes. Try again.", "未能儲存變更，請再試一次。"],
  inaccessible: [" (inaccessible)", "（無法存取）"],
  remove: ["Remove", "移除"],
  removeFolder: ["Remove this folder from the context menu", "從右鍵選單移除此資料夾"],
  chooseFolder: ["Choose a folder in the macOS dialog…", "請在 macOS 視窗中選擇資料夾…"],
  updating: ["Updating the context menu…", "正在更新右鍵選單…"],
  foldersError: ["Can’t load folder settings.", "無法取得資料夾設定。"],
  localBinary: ["Local yt-dlp · ", "本機 yt-dlp · "],
  noBinary: ["yt-dlp not found. Install it, then run install.command.", "找不到 yt-dlp。請先安裝，再執行 install.command。"],
  unknownTitle: ["Title unavailable", "未取得影片標題"],
  copy: ["Copy URL", "複製網址"],
  copied: ["Copied", "已複製"],
  copyHint: ["Right-click to copy the link", "請右鍵複製連結"],
  removeFailure: ["Remove failure · ", "移除失敗紀錄 · "],
  noResponse: ["The local helper didn’t respond.", "本機程式沒有回應。"],
  player: [" · Open in the default player", " · 用預設播放器開啟"],
  play: ["Play ", "播放 "],
  today: ["Today", "今天"],
  playFile: ["Play · ", "播放 · "],
  emptyRecent: ["Right-click a video page and choose yt-dlp-click. Completed downloads will appear here.", "從影片頁按右鍵，選 yt-dlp-click。完成的下載會出現在這裡。"],
  popupDisconnected: ["The panel disconnected. Click the toolbar icon to reopen it.", "下載面板連線已中斷，請重新點開工具列圖示。"],
  loginRetry: ["Retrying with browser cookies", "使用瀏覽器登入狀態重試中"],
  matchName: ["Skipped a matching filename in “{0}”", "「{0}」已有相符檔名，已略過"],
  matchVideo: ["Skipped a video already in “{0}”", "「{0}」已有這支影片，已略過"],
  activeCount: ["{0} active", "{0} 筆進行中"],
  retryNotice: ["Retrying with cookies from {0}.", "正在使用 {0} 的登入狀態重試。"],
  retryOn: ["{0} will retry using {1}.", "{0}將使用 {1} 重試。"],
  retryOff: ["{0} retries are off.", "已關閉{0}的登入重試。"],
  removeFromMenu: ["Remove {0} from the menu", "從選單移除 {0}"],
  progress: ["Download progress for {0}", "{0} 的下載進度"],
  retryStatus: ["Retrying with {0} cookies", "使用 {0} 登入狀態重試中"],
  downloadSize: ["{0} MiB downloaded", "已下載 {0} MiB"]
};

function t(key, ...args) {
  const message = messages[key][isChinese ? 1 : 0];
  return message.replace(/\{(\d+)\}/g, (_, index) => args[index]);
}

// Deferred on extension pages and loaded synchronously in the service worker.
if (typeof document !== "undefined") {
  document.documentElement.lang = uiLanguage;
  for (const node of document.querySelectorAll("[data-i18n]")) {
    node.textContent = t(node.dataset.i18n);
  }
  for (const node of document.querySelectorAll("[data-i18n-aria]")) {
    node.setAttribute("aria-label", t(node.dataset.i18nAria));
  }
}
