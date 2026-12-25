# Privacy · 隱私說明

Applies to yt-dlp-click 0.9.1 for macOS and Chrome. [繁體中文](#繁體中文)

## What happens when you download

yt-dlp-click has no analytics, account service or developer-operated download server. A download starts from your context menu or a retry you request. Chrome passes the selected URL and destination to a local Python helper. For a missing title, the extension can read the current page title or matching link text in the frame you clicked.

- **Network traffic.** yt-dlp contacts the source site, media servers and related services. They receive the requests and your network address. If you choose a mounted network drive, files go to that server. Other people with access to the share may see them. Installing missing tools through Homebrew contacts its package sources.
- **Sign-in.** Both YouTube retry settings default to off. For an enabled verification prompt on a recognized video, the helper can run yt-dlp once more using the selected browser's cookies. This gives yt-dlp access to the browser cookie store. The extension saves the browser choice and does not export cookie values into its history.
- **On screen.** Notifications can show paths, filenames or errors. The popup displays titles, destinations and failure details. Hide sensitive information before sharing your screen.

## Stored data and removal

| Location | Data | How to remove it |
| --- | --- | --- |
| Chrome extension local storage | Browser choices, last viewed failure time and up to 100 failures with URL, title, folder, time and error. URLs can include private query parameters. | Remove an entry in **Failures**. A successful retry or duplicate match clears it too. Removing the extension clears its local settings and history. |
| Mac helper · `folders.json` | Paths shown in the context menu | Remove a folder in **Settings**. Files on disk stay in place. |
| Mac helper · `history.sqlite3` | Up to 20 recent titles, paths and times, a duplicate notice, file identifiers and hashed source identifiers for duplicate checks | The duplicate index has no automatic expiry. To clear the database, quit Chrome after downloads finish and remove the database from the helper directory. This resets duplicate tracking. |

The helper directory is `~/Library/Application Support/yt-dlp-click/`. Chrome profiles using the same macOS account and helper share this directory. Removing the extension alone leaves it in place. See the [uninstall instructions](README.md#update-or-uninstall). Downloaded media, browser cookies and external tools have separate lifecycles.

For bug reports, share only the domain and a redacted error. Never attach cookie files, private links, database files or full diagnostic logs.

## 繁體中文

yt-dlp-click 沒有追蹤分析、帳號服務或由開發者營運的下載伺服器。你按右鍵下載或要求重試時，Chrome 會把網址與目的地交給 Mac 上的 Python 程式。片名缺失時，擴充套件可讀取目前頁面標題或你點選的頁框內相符的連結文字。

- **網路連線**。yt-dlp 會連線至來源網站、影音伺服器及相關服務，對方會收到請求及網路位址。若選擇 NAS，檔案會寫入該伺服器，有共享權限的人可能看得到。透過 Homebrew 補裝工具時會連線至套件來源。
- **登入狀態**。YouTube 的兩種登入重試預設都關閉。若啟用且遇到對應的驗證提示，本機程式可讓 yt-dlp 讀取所選瀏覽器的 Cookie 資料庫，為同一支影片重試一次。擴充套件只記住瀏覽器選項，不會把 Cookie 值寫入下載紀錄。
- **畫面資訊**。通知可能顯示路徑、檔名或錯誤。分享螢幕前，請留意面板中的片名、目的地與失敗原因。

| 儲存位置 | 內容 | 清除方式 |
| --- | --- | --- |
| Chrome 擴充套件本機儲存區 | 瀏覽器選項、上次查看失敗的時間，及最多 100 筆失敗紀錄，含網址、片名、路徑、時間與錯誤。網址可能帶有私人參數。 | 可在「失敗紀錄」逐筆移除。重試成功或確認重複也會移除。解除安裝擴充套件可清除其本機設定與紀錄。 |
| 本機程式的 `folders.json` | 右鍵選單中的資料夾路徑 | 在「設定」移除資料夾，原始檔案會保留。 |
| 本機程式的 `history.sqlite3` | 最多 20 筆近期影片的標題、路徑和時間、重複提示，以及比對用的檔案識別資料和來源雜湊值 | 比對索引沒有自動到期日。若要清除，請等下載結束、退出 Chrome，再移除該資料庫。這也會重設重複下載比對資料。 |

本機程式目錄位於 `~/Library/Application Support/yt-dlp-click/`。同一 macOS 帳號下使用此程式的不同 Chrome 設定檔會共用該目錄。單獨移除擴充套件會保留這些檔案，詳見[解除安裝說明](README.zh-TW.md#維護)。下載的影音、瀏覽器 Cookie 和外部工具各自管理。

回報問題時請只分享網域與遮蔽個資後的錯誤訊息，切勿附上 Cookie 檔、私人連結、資料庫或完整診斷日誌。
