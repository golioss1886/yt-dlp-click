# yt-dlp-click

**English** · [繁體中文](README.zh-TW.md)

macOS · Google Chrome · 0.9.0 Beta · [MITNC-1.0](LICENSE)

Right-click a video page or link in Chrome and choose where to save it. Send a lecture straight to a course folder on a mounted NAS, follow the download in the toolbar, then click the title to play it. Your Mac runs [yt-dlp](https://github.com/yt-dlp/yt-dlp) locally.

![Choose a subfolder from the context menu, watch the download progress and play the saved video](docs/workflow.gif)

*Illustrated workflow with sample data and the Traditional Chinese interface.*

The interface follows Chrome’s display language. All Chinese locales use Traditional Chinese. Other locales use English. After a language change, restart Chrome to refresh the context menu. Saved error messages keep their original wording.

Only download content you have permission to save. Follow the source site's terms.

## Install on macOS

1. Use Google Chrome 123 or later. Extract the project to a permanent folder, then double-click **install.command** in Finder. You can also run `./install.command` from that folder in Terminal.
2. Review the checks for Chrome, Python 3.9+, yt-dlp and ffmpeg. If [Homebrew](https://brew.sh/) is available, type **y** when prompted to install missing tools. The default is **no**. The installer registers and tests the helper for your macOS account.
3. Open `chrome://extensions` → **Developer mode** → **Load unpacked**. Select the **extension** directory. Press **⇧⌘G** in the picker to paste the path printed by the installer. Keep the folder in place.
4. **Settings** opens on first install. Click **Add folder** and pick a local folder or a network drive mounted in Finder. Pin **yt-dlp-click** to see progress.

**Already installed?** Run the updated `./install.command`, then reload yt-dlp-click in `chrome://extensions`. No need to remove it or reconfigure folders.

**Check without changing anything** with `./install.command --check`. This checks the standard Chrome installation paths, tool availability, registration and helper response. The setup checklist in Settings confirms Chrome can reach the helper and read a destination.

Without Homebrew, install [Python](https://www.python.org/downloads/macos/) and [yt-dlp](https://github.com/yt-dlp/yt-dlp#installation) manually as needed. [ffmpeg](https://ffmpeg.org/download.html) is recommended for merging separate video and audio streams. Run the installer again after adding tools.

## Save a video

Right-click a page or link and open **yt-dlp-click → Videos**. For a folder named `Videos` with a subfolder named `Courses`, the menu offers these destinations.

| Menu item | Destination |
| --- | --- |
| Download here | `Videos/` |
| Courses | `Videos/Courses/` |
| Browse subfolders… | Any nested folder you choose under `Videos/` |

The menu shows up to 15 immediate subfolders in name order, excluding hidden folders and symlinks. After changing folders on disk, choose **Manage folders…** → **Refresh**. Removing a menu entry leaves the folder on disk.

Keep Chrome open while downloading. The toolbar icon tracks the latest job. The popup shows all active jobs, with progress for the current audio or video stream and a separate processing stage.

- **Recent** lists the last 20 completed or manually added files. Click a title to open it in the default macOS player. Use **Add existing file…** to add an existing file from a configured folder.
- **Failures** keeps the last 100 failures with time, title when available, URL, destination and reason. Open the popup after a new failure to see the list. Click a title to revisit the source, copy its URL or remove an entry.
- **Duplicates** are checked in the chosen folder after metadata is available. A match skips the media download and offers playback. Files tracked since 0.3.0 can often be recognized after a rename on the same volume. Older files rely on filename or YouTube ID matching. A copy in another folder does not block a download.

The helper uses yt-dlp's default format selection with `--ignore-config` and `--no-playlist`. Bilibili and related media hosts, including `b23.tv`, use `--http-chunk-size 4M` to address some HTTP 567 failures.

## Retry failed downloads

Open **Failures** and select **Retry** to use the saved URL and exact folder with your current sign-in preferences. **Retry all** runs entries with a URL one at a time. Keep Chrome open. Closing the popup is fine.

If a drive is offline, use **Change folder…** to pick another location for this attempt. Cancel to keep the original entry. For future one-click retries, the destination must be inside a configured folder. The picker does not change your menu.

Each retry checks for duplicates. Saved or already present files leave the failure list. Another error updates the same entry. If a saved link has expired, start a fresh download from the video page.

## Optional YouTube sign-in

Under **Settings → YouTube sign-in**, choose a signed-in browser separately for **Age verification** and **Bot check**. Both default to off.

The first attempt runs without browser cookies. For a recognized YouTube video and a matching prompt, yt-dlp can retry once using the selected browser's cookies. If verification is still required, open the video in that browser and complete it there. See [yt-dlp's cookie guide](https://github.com/yt-dlp/yt-dlp/wiki/FAQ#how-do-i-pass-cookies-to-yt-dlp).

## Privacy and permissions

- Chrome provides the context menu and notifications. When the title is missing, the extension can use `activeTab` and `scripting` to look up the page title or matching link text on the page you clicked.
- Using `nativeMessaging`, Chrome passes the URL and destination to the local Python helper. yt-dlp contacts the source site and media servers. Optional sign-in retries give yt-dlp access to browser cookies. Install the helper and yt-dlp only from sources you trust.
- Chrome's local storage holds browser preferences and failures. URLs can contain private query parameters. Redact URLs, titles, paths and account details before sharing logs or screenshots.
- The helper stores destinations in `folders.json` and recent files and duplicate detection data in `history.sqlite3`. Duplicate detection records can outlast the 20 recent entries.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| A folder shows “unavailable” | Reconnect the drive in Finder. Verify the mount path, then open Manage folders… → Refresh. Add the folder again if its path changed. |
| Chrome cannot connect to the helper | Run `./install.command` again and refresh Settings. Confirm that the yt-dlp path appears. |
| Only an audio file remains | Check Failures for video stream errors. Verify ffmpeg is installed and update yt-dlp. |
| No notifications | Allow Google Chrome notifications in macOS System Settings. |

## Update or uninstall

After a helper update, run `./install.command` again. After an extension update, reload yt-dlp-click in `chrome://extensions`. Your folders are preserved.

To uninstall, remove the extension from Chrome. Remove the registration file and helper directory below if you also want to erase the local configuration and history. Media saved elsewhere stays in place.

- `~/Library/Application Support/Google/Chrome/NativeMessagingHosts/local.yt_dlp_click.json`
- `~/Library/Application Support/yt-dlp-click/`

## Tests

Run from the project root on macOS. The JavaScript tests require Node.js.

```sh
python3 -B -m unittest discover -s tests
node --test tests/test_*.js
```

## License

[MIT + NO CLAUDE (MITNC-1.0)](LICENSE) excludes Anthropic and other parties defined in Section 2. This is a source-available license outside the OSI Open Source Definition. See the [upstream license](https://github.com/the-shop/mitnc/blob/v1.0/LICENSE). Separately installed tools such as yt-dlp and ffmpeg retain their own licenses.
