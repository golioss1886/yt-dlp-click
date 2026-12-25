# yt-dlp-click

[English](README.md) · **繁體中文**

[![Beta 0.9.1](https://img.shields.io/badge/beta-0.9.1-225c43)](https://github.com/golioss1886/yt-dlp-click/releases/tag/v0.9.1)
![macOS](https://img.shields.io/badge/macOS-Apple-354b44)
![Chrome 123+](https://img.shields.io/badge/Chrome-123%2B-245991)
[![MIT](https://img.shields.io/badge/license-MIT-225c43)](LICENSE)

**按右鍵，選資料夾，下載時就完成分類。**

直接把影片存到 Mac、外接磁碟或已掛載 NAS 的「影片／課程」。由本機的 [yt-dlp](https://github.com/yt-dlp/yt-dlp) 負責下載，在 Chrome 工具列就能查看進度、播放檔案，或重新下載失敗的影片。

**[下載 macOS 安裝包 ↗](https://github.com/golioss1886/yt-dlp-click/releases/download/v0.9.1/yt-dlp-click-macos.zip)** · [安裝方式](#安裝) · [更新紀錄](CHANGELOG.md) · [隱私說明](PRIVACY.md#繁體中文)

![操作示意圖，從右鍵選單選取課程子資料夾，在工具列查看進度及播放近期影片](docs/workflow.gif)

*操作示意動畫，使用虛構的片名及資料夾。*

介面跟隨 Chrome 的顯示語言。所有中文語系使用繁體中文，其他語系使用英文。變更顯示語言後，請重新啟動 Chrome 以更新右鍵選單。過去儲存的錯誤訊息會保留原文。

請只下載你有權儲存的內容，並遵守來源網站的使用條款。

## 安裝

1. 使用 Google Chrome 123 以上版本。把 **yt-dlp-click-macos.zip** 解壓縮到固定位置，雙擊 **install.command**，或在專案目錄執行 `./install.command`。
2. 安裝程式會檢查 Chrome、Python 3.9 以上版本、yt-dlp、ffmpeg 和 Deno。若已有 [Homebrew](https://brew.sh/)，可在提示時輸入 **y** 補裝缺少的工具，預設不安裝。接著會為目前的 macOS 使用者註冊並測試本機程式。
3. 開啟 `chrome://extensions`，啟用「開發人員模式」，點「載入未封裝項目」。選取 **extension** 資料夾，可按 **⇧⌘G** 貼上安裝程式列出的路徑。載入後請保留該資料夾。
4. 首次載入會自動開啟設定頁。點「新增資料夾」，選擇本機資料夾或 Finder 已掛載的網路磁碟。從 Chrome 工具列釘選 **yt-dlp-click** 即可查看進度。

**已安裝舊版？** 請在原專案位置更新檔案，確保 Chrome 仍載入同一個 extension 資料夾。執行新版的 `./install.command`，再到 `chrome://extensions` 重新載入 yt-dlp-click 即可。無須移除或重新設定資料夾。

**只想檢查環境？** 執行 `./install.command --check` 可檢查 Chrome 標準安裝位置、工具、本機程式註冊和回應，不會修改設定。設定頁的檢查清單則可確認 Chrome 是否已連上本機程式及讀取目的地。

若沒有 Homebrew，可自行安裝 [Python](https://www.python.org/downloads/macos/) 和 [yt-dlp](https://github.com/yt-dlp/yt-dlp#installation)。建議安裝 [ffmpeg](https://ffmpeg.org/download.html) 以合併分開的影音串流。補裝工具後請再次執行安裝程式。

<details>
<summary>校驗安裝包與處理 macOS 安全提示</summary>

將 [SHA256SUMS.txt](https://github.com/golioss1886/yt-dlp-click/releases/download/v0.9.1/SHA256SUMS.txt) 與 ZIP 放在同一個資料夾。解壓縮前，在該資料夾執行 `shasum -a 256 -c SHA256SUMS.txt`。若校驗失敗，請停止安裝並重新下載兩個檔案。校驗碼用於比對檔案內容，無法證明發布者身分。

安裝腳本未經 Apple 公證。若 macOS 阻擋執行，請先核對來源、檢視腳本並參閱 [Apple 安全提示說明](https://support.apple.com/zh-tw/102445)，保留系統安全防護。

</details>

**YouTube 支援**需要 JavaScript 執行環境及 EJS 元件。安裝程式會檢查 Deno 和本機 yt-dlp 回報的資訊，不會請求影片。若未偵測到元件，請參閱 [yt-dlp 官方 EJS 指南](https://github.com/yt-dlp/yt-dlp/wiki/EJS)。其他網站仍可能正常下載。

## 使用

假設你加入「影片」，裡面有「課程」和「訪談」。在影片頁面或影片連結上按右鍵，打開 **yt-dlp-click → 影片**，然後選擇：

| 選項 | 下載位置 |
| --- | --- |
| 下載到這裡 | 影片 |
| 課程 | 影片/課程 |
| 訪談 | 影片/訪談 |
| 瀏覽子資料夾… | 從「影片」開始，用 macOS 選擇器指定任意深度，例如 影片/課程/攝影 |

右鍵選單會依名稱排序，列出前 15 個第一層的非隱藏實體子資料夾。更多項目可從「瀏覽子資料夾…」選取。調整磁碟上的資料夾後，可在「管理資料夾…」按「重新整理」。設定中的「移除」只會移除選單入口。

Bilibili 影片和 `b23.tv` 分享短鏈會自動使用 `--http-chunk-size 4M` 分段下載，以處理部分影像伺服器回傳 HTTP 567 的情況。

下載期間請保持 Chrome 開啟。開始、完成和失敗會顯示 Chrome 通知。若沒看到通知，可在 macOS「系統設定 → 通知」允許 Google Chrome 傳送通知。首次寫入「下載項目」等受保護位置時，macOS 可能會要求檔案存取權。

## 重新下載

在「失敗紀錄」點「重新下載」，就會沿用原網址與完整目的地，並套用目前的登入偏好。「全部重試」會逐筆處理有網址的紀錄。可關閉工具列面板，請保持 Chrome 開啟。

NAS 離線時，可點「更換資料夾…」另選這次的下載位置。取消會保留原紀錄。另選的位置不會自動加入右鍵選單，日後要一鍵重試，目的地須在已設定的資料夾內。

每次重試會重新檢查重複影片。成功下載或確認已有檔案後，該筆紀錄會自動移除。再次失敗只更新原紀錄。若網址已過期，請回影片頁重新下載。

## YouTube 登入驗證

在 **yt-dlp-click → 設定 → YouTube 登入驗證** 可以分別為「年齡驗證」和「真人驗證」指定已登入 YouTube 的瀏覽器。看到 `Sign in to confirm you’re not a bot` 時，使用「真人驗證」選項。兩項都預設關閉，升級會保留原本的年齡驗證設定。

初次下載使用一般流程。若 YouTube 要求已啟用的驗證，本機 yt-dlp 會使用對應瀏覽器的 Cookie 對同一支影片重試一次，面板會顯示重試狀態。若仍要求驗證，請用該瀏覽器的一般視窗開啟影片，登入並完成畫面上的驗證，確認能播放後再下載。擴充套件只儲存瀏覽器選項。[yt-dlp 登入 Cookie 說明](https://github.com/yt-dlp/yt-dlp/wiki/FAQ#how-do-i-pass-cookies-to-yt-dlp)

## 重複下載

選好目的地後，yt-dlp-click 會先取得來源的影片資訊，再檢查該層資料夾。找到同一支影片就略過媒體下載，也會在 Chrome 通知和工具列面板顯示檔名。點提醒即可播放現有檔案。若檔案只在另一個子資料夾，仍會下載到你這次選的位置。

從 0.3.0 開始，擴充套件會記住來源與本機檔案的關聯，因此在同一磁碟改名後通常也能辨認。舊檔會比對 yt-dlp 預設檔名，YouTube 也可用檔名末尾保留的影片 ID 辨認。若舊檔已改名且缺少可辨認的 ID，可能會再次下載。

## 看進度與播放

右鍵選好目的地後，點工具列的 yt-dlp-click 就能看見準備中的任務。

「失敗紀錄」會在這台 Mac 的 Chrome 保留最近 100 筆下載失敗的時間、影片標題、網址、目的地和原因，重開瀏覽器也能查看。若有新失敗，開啟面板時會先顯示失敗清單。點片名可開啟原網址，也能複製網址或移除單筆紀錄。取消選擇資料夾和略過重複影片都不會列入。

片名優先採用 yt-dlp 回報的標題。若磁碟斷線等問題讓下載提早中止，擴充套件會使用右鍵操作時的分頁標題或影片連結文字。若網頁沒有提供可辨識的標題，面板會顯示「未取得影片標題」和可用的網址。

下載時，工具列圖示底部會顯示最近啟動那筆下載的進度條。點開圖示可同時看每筆下載。百分比是目前影音串流的進度，後製時會顯示「處理影音中」。來源未提供總大小時，面板會顯示已下載容量。

「近期影片」保留最近 20 筆完成或手動加入的影音檔，點片名即可用 Mac 的預設播放器開啟。紀錄儲存在這台 Mac，重新開啟 Chrome 後仍可查看。若檔案已搬移或刪除，面板會提示找不到影片。

上一版下載的影片可用「加入舊影片…」從已設定資料夾中選取。清單時間為下載完成或手動加入的時間。

下載使用本機 yt-dlp 的預設格式和檔名，工作目錄是所選的目的地。擴充套件使用 `--ignore-config` 以確保輸出位置，也使用 `--no-playlist` 讓同時含有單部影片與播放清單的連結優先下載該部影片。

## 隱私與權限

- 右鍵選單和通知用於啟動下載與回報結果。需要補足影片標題時，擴充套件會用 `activeTab` 和 `scripting` 在你操作的頁面讀取標題或對應的連結文字。
- `nativeMessaging` 讓 Chrome 將網址和目的地交給 Mac 上的 Python 程式。yt-dlp 會連線到來源網站和影音伺服器。若開啟登入重試，yt-dlp 會讀取所選瀏覽器的 Cookie。請只使用你信任的安裝來源。
- Chrome 的本機儲存空間保留登入選項與失敗紀錄。網址可能包含私密查詢參數，分享截圖或回報問題前請遮蔽網址、片名、資料夾路徑和帳號資訊。
- Mac 上的 `folders.json` 保存目的地，`history.sqlite3` 保存近期影片與重複下載比對資料。比對資料可能比最近 20 筆影片保存得更久。這些檔案都位於下方的本機程式目錄。

## 常見問題

- **資料夾顯示「無法使用」**。先到 Finder 確認磁碟已掛載且路徑相同，再到「管理資料夾… → 重新整理」。若掛載路徑已改變，請重新加入正確的資料夾。
- **無法連上本機程式**。重新執行 `./install.command`，到設定頁按「重新整理」，確認畫面列出 yt-dlp 的位置。
- **只剩音訊檔**。先看「失敗紀錄」有沒有影像串流錯誤，再確認已安裝 ffmpeg，並保持 yt-dlp 為最新版本。

## 維護

更新本機程式後，重新執行 `install.command`。更新擴充套件後，在 `chrome://extensions` 點 yt-dlp-click 的重新載入按鈕。已設定的下載資料夾會保留。

本機程式和資料夾清單位於 `~/Library/Application Support/yt-dlp-click/`。Chrome 的註冊檔位於 `~/Library/Application Support/Google/Chrome/NativeMessagingHosts/local.yt_dlp_click.json`。解除安裝時可在 Chrome 移除擴充套件，並在 Finder 移除上述程式目錄與註冊檔。

移除本機程式目錄也會刪除資料夾設定和近期影片紀錄，下載到其他位置的影音檔會保留。

[回報問題](https://github.com/golioss1886/yt-dlp-click/issues/new?template=bug_report.yml)時請附上版本與遮蔽個資後的錯誤訊息，切勿附上 Cookie 或私人網址。

## 測試

在 macOS 的專案根目錄執行以下指令。JavaScript 測試需要 Node.js。

```sh
python3 -B -m unittest discover -s tests
node --test tests/test_*.js
```

## 授權

本專案採用 [MIT 授權條款](LICENSE)。另行安裝的 yt-dlp 和 ffmpeg 各自適用原授權。
