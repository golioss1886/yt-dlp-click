"""macOS native messaging host for yt-dlp-click. One request per Chrome port."""

import fcntl
import hashlib
import heapq
import json
import os
import re
import shutil
import sqlite3
import struct
import subprocess
import sys
import tempfile
import time
import unicodedata
from contextlib import closing
from contextvars import ContextVar
from pathlib import Path
from urllib.parse import parse_qs, urlsplit


APP_DIR = Path.home() / "Library/Application Support/yt-dlp-click"
FOLDER_FILE = APP_DIR / "folders.json"
MENU_CHILDREN = 15
HISTORY_LIMIT = 20
BILIBILI_DOMAINS = ("bilibili.com", "b23.tv", "bilivideo.com", "bilivideo.cn", "bilibili.tv", "biliintl.com")
COOKIE_BROWSERS = {
    "chrome": "Chrome", "edge": "Edge", "firefox": "Firefox", "safari": "Safari", "brave": "Brave",
}
AGE_MESSAGE = re.compile(
    r"confirm (?:your|their) age|verify (?:your|their) age|age[- ]restricted|age[- ]verification|"
    r"\bage_(?:verification|check)_required\b|(?:may be )?inappropriate for some users|"
    r"年[齡龄](?:限制|[驗验][證证])|(?:確認|确认|驗證|验证)(?:您|你)?的?年[齡龄]", re.I)
BOT_MESSAGE = re.compile(
    r"sign in to confirm you(?:['’]re| are) not a bot\b|"
    r"(?:請|请)?(?:登入|登录)以?(?:確認|确认)(?:您|你)(?:不是|並非|并非)(?:機器人|机器人)", re.I)
MEDIA_EXTENSIONS = frozenset(
    ".mp4 .m4v .mov .webm .mkv .avi .mpg .mpeg .ts .m2ts .flv .3gp .ogv "
    ".mp3 .m4a .aac .opus .ogg .oga .wav .weba .flac .ac3 .aiff .mka".split()
)

# Older extensions do not send a language and expect Traditional Chinese.
_language = ContextVar("language", default="zh-TW")


def tr(zh, en):
    return en if _language.get() == "en" else zh


# Pass paths as AppleScript arguments so quotes and non-ASCII names remain literal.
PICK_FOLDER = """
on run argv
    activate
    try
        if (count of argv) = 1 then
            set picked to choose folder with prompt (item 1 of argv)
        else
            set baseFolder to POSIX file (item 2 of argv) as alias
            set picked to choose folder with prompt (item 1 of argv) default location baseFolder
        end if
        return POSIX path of picked
    on error number -128
        return ""
    end try
end run
"""


PICK_VIDEO = """
on run argv
    activate
    try
        set baseFolder to POSIX file (item 2 of argv) as alias
        set picked to choose file with prompt (item 1 of argv) default location baseFolder
        return POSIX path of picked
    on error number -128
        return ""
    end try
end run
"""


def choose_path(script, prompt, *paths):
    args = ["/usr/bin/osascript", "-e", script, prompt, *map(str, paths)]
    result = subprocess.run(args, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    if result.returncode:
        raise ValueError(tr("無法開啟選擇器。", "Could not open the picker. ") + result.stderr.strip())
    # osascript adds a single newline. Preserve whitespace in actual path names.
    path = result.stdout.removesuffix("\n")
    return Path(path).resolve(strict=True) if path else None


def pick_folder(root=None):
    if root is None:
        return choose_path(PICK_FOLDER, tr("選擇要加入 yt-dlp-click 右鍵選單的資料夾",
                                           "Choose a folder to add to the yt-dlp-click menu"))
    return choose_path(PICK_FOLDER, tr("選擇此資料夾或它的子資料夾來下載",
                                       "Download to this folder or one of its subfolders"), root)


def roots():
    try:
        values = json.loads(FOLDER_FILE.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return []
    if not isinstance(values, list) or not all(isinstance(p, str) and Path(p).is_absolute() for p in values):
        raise ValueError(tr("資料夾設定格式有誤：", "Invalid folder settings in ") + str(FOLDER_FILE))
    return values


def edit_roots(action, path):
    APP_DIR.mkdir(parents=True, exist_ok=True)
    with (APP_DIR / "folders.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        saved = roots()
        if action == "add" and path not in saved:
            saved.append(path)
        elif action == "remove" and path in saved:
            saved.remove(path)
        else:
            return
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=APP_DIR, delete=False) as tmp:
            json.dump(saved, tmp, ensure_ascii=False)
        os.replace(tmp.name, FOLDER_FILE)


def describe_folder(path):
    root = Path(path)
    item = {"path": path, "name": root.name or path, "available": False, "children": []}
    try:
        if root.resolve(strict=True) != root:
            return item
        with os.scandir(root) as entries:
            names = (e.name for e in entries if not e.name.startswith(".") and e.is_dir(follow_symlinks=False))
            item["children"] = heapq.nsmallest(MENU_CHILDREN, names, key=lambda s: (s.casefold(), s))
        item["available"] = True
    except (OSError, RuntimeError):
        pass  # Ejected drives and stale roots remain removable in Settings.
    return item


def history_db():
    APP_DIR.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(APP_DIR / "history.sqlite3", timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("""CREATE TABLE IF NOT EXISTS downloads (
        id INTEGER PRIMARY KEY AUTOINCREMENT, path TEXT UNIQUE NOT NULL,
        title TEXT NOT NULL, finished INTEGER NOT NULL)""")
    # File identity survives a rename on the same volume, independently of the recent list.
    db.execute("""CREATE TABLE IF NOT EXISTS video_sources (
        device INTEGER, inode TEXT, born REAL, size INTEGER, source TEXT NOT NULL,
        PRIMARY KEY (device, inode))""")
    db.execute("CREATE INDEX IF NOT EXISTS source_lookup ON video_sources(source)")
    db.execute("""CREATE TABLE IF NOT EXISTS duplicate_notice (
        slot INTEGER PRIMARY KEY, file_id INTEGER NOT NULL, by_name INTEGER NOT NULL)""")
    return db


def record_file(folder, filepath, title, *, source=None, duplicate_by_name=None):
    path = (folder / filepath).resolve(strict=True)
    if not path.is_relative_to(folder) or not path.is_file() or path.suffix.lower() not in MEDIA_EXTENSIONS:
        return False
    with closing(history_db()) as db, db:
        insert = "INSERT OR IGNORE" if duplicate_by_name is not None else "INSERT OR REPLACE"
        db.execute(insert + " INTO downloads (path, title, finished) VALUES (?, ?, ?)",
                   (str(path), title or path.stem, int(time.time() * 1000)))
        if source:
            stat = path.stat()
            db.execute("INSERT OR REPLACE INTO video_sources VALUES (?, ?, ?, ?, ?)",
                       (stat.st_dev, str(stat.st_ino), stat.st_birthtime, stat.st_size, source))
        db.execute("DELETE FROM downloads WHERE id NOT IN (SELECT id FROM downloads ORDER BY id DESC LIMIT ?)",
                   (HISTORY_LIMIT,))
        file_id = db.execute("SELECT id FROM downloads WHERE path = ?", (str(path),)).fetchone()["id"]
        if duplicate_by_name is None:
            db.execute("DELETE FROM duplicate_notice")
        else:
            db.execute("INSERT OR REPLACE INTO duplicate_notice VALUES (1, ?, ?)", (file_id, duplicate_by_name))
        return file_id


def existing_video(folder, source, extractor, video_id, expected):
    """Only inspect finished media in this exact destination. Never follow links."""
    expected = unicodedata.normalize("NFC", Path(expected).stem)
    id_suffix = unicodedata.normalize("NFC", f" [{video_id}]")
    collision = False
    fallback = None
    with closing(history_db()) as db, os.scandir(folder) as entries:
        tracked = {int(r["inode"]) for r in db.execute("SELECT inode FROM video_sources WHERE source=?", (source,))}
        for entry in entries:
            path = Path(entry.path)
            if path.suffix.lower() not in MEDIA_EXTENSIONS:
                continue
            stem = unicodedata.normalize("NFC", path.stem)
            legacy_id = extractor == "youtube" and stem.endswith(id_suffix)
            if stem != expected and not legacy_id and entry.inode() not in tracked:
                continue
            if not entry.is_file(follow_symlinks=False):
                collision |= stem == expected
                continue
            try:
                stat = entry.stat(follow_symlinks=False)
            except FileNotFoundError:
                continue
            known = db.execute("SELECT source FROM video_sources WHERE device=? AND inode=? AND born=? AND size=?",
                               (stat.st_dev, str(stat.st_ino), stat.st_birthtime, stat.st_size)).fetchone()
            if known and known["source"] == source:
                return path, False, ""
            if stem == expected:
                if known or not stat.st_size:
                    collision = True
                else:
                    fallback = path
            elif not known and stat.st_size and legacy_id:
                fallback = path
    return fallback, True, (" [" + source[:12] + "]" if collision else "")


def duplicate_notice():
    with closing(history_db()) as db:
        row = db.execute("""SELECT d.id, d.path, n.by_name FROM duplicate_notice AS n
                            JOIN downloads AS d ON d.id = n.file_id WHERE n.slot = 1""").fetchone()
    if row:
        path = Path(row["path"])
        return {"id": row["id"], "filename": path.name, "folder": str(path.parent), "byName": bool(row["by_name"])}


def recent_files():
    with closing(history_db()) as db:
        return [{"id": row["id"], "title": row["title"], "folder": str(Path(row["path"]).parent),
                 "finished": row["finished"]}
                for row in db.execute("SELECT * FROM downloads ORDER BY id DESC LIMIT ?", (HISTORY_LIMIT,))]


def import_video():
    available = [Path(p) for p in roots() if Path(p).is_dir() and Path(p).resolve() == Path(p)]
    if not available:
        raise ValueError(tr("請先在「資料夾設定」加入影片所在的資料夾。", "In Settings, add the folder containing the video first."))
    path = choose_path(PICK_VIDEO, tr("選擇先前下載的影片", "Choose a previously downloaded video"), available[0])
    if path is None:
        return
    folder = next((p for p in available if path.is_relative_to(p)), None)
    if folder is None:
        raise ValueError(tr("請選擇已設定資料夾裡的影片。", "Choose a video inside a configured folder."))
    if not record_file(folder, path, path.stem):
        raise ValueError(tr("請選擇影片或音訊檔。", "Choose a video or audio file."))


def open_video(file_id):
    if type(file_id) is not int or not 0 < file_id < 2**63:
        raise ValueError(tr("請從近期影片選擇檔案。", "Select a file from Recent."))
    with closing(history_db()) as db:
        row = db.execute("SELECT path FROM downloads WHERE id = ?", (file_id,)).fetchone()
    if row is None:
        raise ValueError(tr("這筆下載紀錄已更新，請重新打開近期影片。", "This entry has changed. Reopen Recent."))
    path = Path(row["path"])
    if not path.is_file() or path.resolve() != path or path.suffix.lower() not in MEDIA_EXTENSIONS:
        raise ValueError(tr("找不到原本的影片，檔案可能已移動或刪除。", "Video not found. It may have been moved or deleted."))
    result = subprocess.run(["/usr/bin/open", str(path)], capture_output=True, stdin=subprocess.DEVNULL)
    if result.returncode:
        raise ValueError(tr("macOS 無法開啟影片，請確認此格式已有預設播放器。", "macOS couldn’t open this file. Check the default player for this format."))


def check_destination(folder, url, fields, lock):
    extractor, video_id, webpage, expected, title = fields
    extractor = extractor.casefold()
    # Generic IDs can be just "video". Keep their original URL in the hashed identity.
    identity = [extractor, video_id]
    if extractor == "generic":
        identity.append((webpage or url).split("#", 1)[0])
    source = hashlib.sha256(json.dumps(identity).encode()).hexdigest()
    # Same folder and ID share one byte-range lock across native hosts. Other
    # transfers proceed independently. Closing the descriptor releases it on failure.
    fcntl.lockf(lock, fcntl.LOCK_UN)
    directory = folder.stat()
    lock_key = hashlib.sha256(json.dumps([directory.st_dev, directory.st_ino, video_id]).encode()).digest()
    offset = int.from_bytes(lock_key[:7], "big")
    fcntl.lockf(lock, fcntl.LOCK_EX, 1, offset)
    path, by_name, suffix = existing_video(folder, source, extractor, video_id, expected)
    if path is not None:
        try:
            file_id = record_file(folder, path, title, duplicate_by_name=by_name)
        except FileNotFoundError:
            file_id = None
        if not file_id:
            path = None
    notice = None
    if path is not None:
        notice = {"event": "duplicate", "id": file_id, "filename": path.name,
                  "folder": str(folder), "byName": by_name}
    return source, {"skip": notice is not None, "suffix": suffix}, notice


def youtube_video_id(url):
    """Identify direct YouTube video links, including Shorts and mobile share links."""
    parts = urlsplit(url)
    host = parts.hostname
    if parts.scheme not in ("https", "http") or parts.username is not None:
        return None
    path = parts.path.strip("/")
    if host in ("youtu.be", "www.youtu.be"):
        video_id = path
    elif host in ("youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com",
                  "youtube-nocookie.com", "www.youtube-nocookie.com"):
        if path == "watch":
            video_id = parse_qs(parts.query).get("v", [""])[0]
        else:
            kind, _, video_id = path.partition("/")
            if kind not in ("shorts", "embed", "live", "v"):
                return None
    else:
        return None
    return video_id if re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id) else None


class YouTubeVerificationRequired(ValueError):
    def __init__(self, video_id):
        self.label = tr(*self.labels)
        super().__init__(tr(f"YouTube 要求{self.label}。", f"YouTube requires {self.label.lower()}."))
        self.video_id = video_id


class YouTubeAgeRestricted(YouTubeVerificationRequired):
    labels = ("年齡驗證", "Age verification")
    setting = "ageCookieBrowser"
    event = "ageRetry"


class YouTubeBotCheck(YouTubeVerificationRequired):
    labels = ("真人驗證", "Bot check")
    setting = "botCookieBrowser"
    event = "botRetry"


def transfer(binary, folder, url, emit, track, *, cookie_browser=""):
    # JSON-escaped fields keep titles and paths containing tabs or newlines on a single line.
    args = [binary, "--ignore-config", "--no-playlist", "--no-simulate", "--newline", "--color", "never",
            "--plugin-dirs", str(Path(__file__).resolve().parent / "plugins"),
            "--use-postprocessor", "ClickCheck:when=pre_process", "--match-filters", "!ydc_existing",
            "--no-overwrites", "-o", "%(title)s [%(id)s]%(ydc_suffix|)s.%(ext)s",
            "--progress", "--progress-delta", "0.4",
            "--progress-template", 'download:YDC_PROGRESS [%(progress.status)j,%(progress.downloaded_bytes|0)s,'
                                   '%(progress.total_bytes,progress.total_bytes_estimate|0)s]',
            "--print", "before_dl:YDC_TITLE %(title)j",
            "--print", "after_move:YDC_FILE [%(filepath)j,%(title)j]"]
    hostname = (urlsplit(url).hostname or "").rstrip(".")
    if any(hostname == domain or hostname.endswith("." + domain) for domain in BILIBILI_DOMAINS):
        # Some Bilibili media servers require byte-range requests for the video stream.
        args.extend(["--http-chunk-size", "4M"])
    video_id = youtube_video_id(url)
    if cookie_browser:
        if not video_id or url != f"https://www.youtube.com/watch?v={video_id}" or cookie_browser not in COOKIE_BROWSERS:
            raise ValueError(tr("無法對這個網址使用瀏覽器登入狀態。", "Browser cookies can’t be used for this URL."))
        args.extend(["--cookies-from-browser", cookie_browser])
    elif video_id:
        # yt-dlp may report the age restriction before a generic final no-formats error.
        args.append("--no-quiet")
    args.extend(["--", url])
    APP_DIR.mkdir(parents=True, exist_ok=True)
    skipped = saved = 0
    source = None
    with (APP_DIR / "transfers.lock").open("a+b") as lock, subprocess.Popen(
            args, cwd=folder, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace") as process, process.stdin:
        if not cookie_browser:
            emit({"event": "started", "folder": str(folder)})
        last_error = ""
        age_notice = False
        for line in process.stdout:
            tag, _, payload = line.rstrip("\r\n").partition(" ")
            if tag == "YDC_CHECK":
                fields = json.loads(payload)
                # The destination scan can fail before yt-dlp reaches before_dl.
                if track and fields[4]:
                    emit({"event": "metadata", "title": fields[4]})
                source, decision, notice = check_destination(folder, url, fields, lock)
                if notice:
                    skipped += 1
                    if track:
                        emit(notice)
                process.stdin.write(json.dumps(decision) + "\n")
                process.stdin.flush()
            elif tag == "YDC_TITLE" and track:
                emit({"event": "title", "title": json.loads(payload)})
            elif tag == "YDC_PROGRESS" and track:
                status, received, total = json.loads(payload)
                percent = min(100, max(0, int(100 * received / total))) if total > 0 else None
                emit({"event": "progress", "phase": "processing" if status == "finished" else "downloading",
                      "percent": percent, "bytes": received})
            elif tag == "YDC_FILE":
                filepath, title = json.loads(payload)
                saved += 1
                if record_file(folder, filepath, title, source=source) and track:
                    emit({"event": "saved"})
            elif video_id and line.removeprefix("WARNING: ").startswith(f"[youtube] {video_id}: ") and AGE_MESSAGE.search(payload):
                age_notice = True
            elif line.startswith("ERROR:") or (not tag.startswith("YDC_") and not last_error):
                last_error = line.strip()
        if process.wait():
            prefix = f"ERROR: [youtube] {video_id}: "
            if video_id and last_error.startswith(prefix):
                reason = last_error[len(prefix):]
                if BOT_MESSAGE.match(reason):
                    raise YouTubeBotCheck(video_id)
                if AGE_MESSAGE.search(reason) or (age_notice and re.search(
                        r"requested format is not available|no (?:video )?formats found", reason, re.I)):
                    raise YouTubeAgeRestricted(video_id)
            if cookie_browser:
                browser_name = COOKIE_BROWSERS[cookie_browser]
                if re.search(r"cookies? database|(?:find|copy|extract|decrypt).*?cookies?|keychain|"
                             r"permission denied|operation not permitted", last_error, re.I):
                    raise ValueError(tr(
                        f"yt-dlp 無法使用 {browser_name} 的登入狀態。請確認已登入 YouTube，並檢查 macOS 的存取權限。",
                        f"yt-dlp couldn’t use {browser_name} cookies. Check your YouTube sign-in and macOS permissions."
                    ))
                raise ValueError(tr(
                    f"使用 {browser_name} 重試後仍下載失敗。請確認該瀏覽器能播放這支影片。",
                    f"Retry failed. Confirm that you can play the video in {browser_name}."
                ))
            raise ValueError(last_error[:600] or tr("yt-dlp 下載失敗，請確認網址與資料夾權限。", "Download failed. Check the URL and folder permissions."))
    return {"skipped": skipped, "saved": saved}


def configured_root(request):
    root_path = request.get("root")
    if root_path not in roots():
        raise ValueError(tr("這個資料夾已從設定中移除。", "This folder was removed from Settings."))
    root = Path(root_path)
    if not root.is_dir() or root.resolve(strict=True) != root:
        raise ValueError(tr("找不到原本的資料夾，請確認磁碟已連接並重新整理。", "Folder not found. Reconnect the drive and click Refresh in Settings."))
    return root


def destination(request, root):
    action = request["action"]
    if action == "relocate":
        # A fresh picker grants access for this attempt only. Do not register a new root.
        return choose_path(PICK_FOLDER, tr("選擇這次重新下載的資料夾", "Choose a folder for this retry"))
    if action == "retry":
        # Old history entries only have an absolute path. Never create missing mounts
        # or follow a replaced symlink, even inside an otherwise trusted folder.
        value = request.get("folder")
        if not isinstance(value, str) or not any(Path(value).is_relative_to(root) for root in roots()):
            raise ValueError(tr("原位置不在已設定的資料夾內，請更換資料夾。",
                                "The original location is no longer configured. Choose another folder."))
        folder = Path(value)
        if not folder.is_dir() or folder.resolve(strict=True) != folder:
            raise ValueError(tr("找不到原本的資料夾，請重新連接磁碟或更換資料夾。",
                                "Folder not found. Reconnect the drive or choose another folder."))
        return folder

    if request["action"] == "browse":
        folder = pick_folder(root)
        if folder is None:
            return None
    else:
        child = request.get("child", "")
        if not isinstance(child, str) or (child and Path(child).name != child):
            raise ValueError(tr("無效的子資料夾名稱。", "Invalid subfolder name."))
        folder = (root / child).resolve(strict=True)
    if not folder.is_relative_to(root) or not folder.is_dir():
        raise ValueError(tr("請選擇已設定的資料夾或它裡面的子資料夾。", "Choose a configured folder or one of its subfolders."))
    return folder


def download(request, emit):
    root = configured_root(request) if request["action"] in ("download", "browse") else None
    url = request.get("url")
    if not isinstance(url, str) or urlsplit(url).scheme not in ("http", "https") or not urlsplit(url).hostname:
        raise ValueError(tr("請選擇 HTTP 或 HTTPS 網址。", "Choose an HTTP or HTTPS URL."))
    binary = shutil.which("yt-dlp")
    if not binary:
        raise ValueError(tr("找不到 yt-dlp。請先安裝 yt-dlp，再重新執行 install.command。", "Install yt-dlp, then run install.command again."))
    folder = destination(request, root)
    if folder is None:
        return {"cancelled": True}
    if request["action"] == "relocate":
        emit({"event": "destination", "folder": str(folder)})
    if not os.access(folder, os.W_OK):
        raise ValueError(tr("無法寫入資料夾：", "Can’t write to folder ") + str(folder))

    # cwd fixes the output location even for folder names containing %, $ or ~.
    track = request.get("track") is True
    try:
        counts = transfer(binary, folder, url, emit, track)
    except YouTubeVerificationRequired as error:
        browser = request.get(error.setting)
        if not isinstance(browser, str) or browser not in COOKIE_BROWSERS:
            raise ValueError(tr(
                f"YouTube 要求{error.label}。請先在瀏覽器登入並完成驗證，再到 yt-dlp-click 的「設定 → "
                f"YouTube 登入驗證 → {error.label}」選擇能播放這支影片的瀏覽器，然後重新下載。",
                f"YouTube requested verification. Sign in and complete it in your browser. Select that browser "
                f"in Settings → YouTube sign-in → {error.label}, then try again."
            )) from None
        # Retry the single video over HTTPS, without forwarding arbitrary URL parameters or redirects.
        retry_url = f"https://www.youtube.com/watch?v={error.video_id}"
        if track:
            emit({"event": error.event, "browser": COOKIE_BROWSERS[browser]})
        try:
            counts = transfer(binary, folder, retry_url, emit, track, cookie_browser=browser)
        except YouTubeVerificationRequired as retry_error:
            raise ValueError(tr(
                f"YouTube 仍要求{retry_error.label}。請在 {COOKIE_BROWSERS[browser]} 的一般視窗開啟這支影片，"
                "登入並完成驗證，確認能播放後再下載。",
                f"YouTube still requires verification ({retry_error.label}). Open the video in a regular "
                f"{COOKIE_BROWSERS[browser]} window, sign in and confirm playback before retrying."
            )) from None
    return {"folder": str(folder), **counts}


def handle(request, emit):
    token = _language.set(request.get("language", "zh-TW"))
    try:
        return dispatch(request, emit)
    finally:
        _language.reset(token)


def environment():
    return {"binary": shutil.which("yt-dlp"), "ffmpeg": shutil.which("ffmpeg"),
            "deno": shutil.which("deno"), "python": sys.version.split()[0], "helperVersion": "0.9.1"}


def dispatch(request, emit):
    action = request.get("action")
    if action == "recent":
        return {"files": recent_files(), "duplicate": duplicate_notice()}
    if action == "import":
        import_video()
        return {}
    if action == "open":
        open_video(request.get("id"))
        return {}
    if action == "status":
        return environment()
    if action == "list":
        return {"folders": [describe_folder(p) for p in roots()], **environment()}
    if action == "add":
        picked = pick_folder()
        if picked is not None:
            edit_roots("add", str(picked))
        return {"cancelled": picked is None}
    if action == "remove":
        edit_roots("remove", request.get("root"))
        return {}
    if action in ("download", "browse", "retry", "relocate"):
        return download(request, emit)
    raise ValueError(tr("無法辨識這個操作。", "Unknown action."))


def send(payload):
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    sys.stdout.buffer.write(struct.pack("=I", len(data)) + data)
    sys.stdout.buffer.flush()


def main():
    stream = sys.stdin.buffer
    header = stream.read(4)
    if not header:
        return
    try:
        if len(header) != 4:
            raise ValueError(tr("無效的訊息標頭。", "Invalid message header."))
        size, = struct.unpack("=I", header)
        if not 0 < size <= 1024 * 1024:
            raise ValueError(tr("無效的訊息長度。", "Invalid message length."))
        payload = stream.read(size)
        if len(payload) != size:
            raise ValueError(tr("訊息不完整。", "Incomplete message."))
        request = json.loads(payload)
        if not isinstance(request, dict):
            raise ValueError(tr("無效的訊息。", "Invalid message."))
        send({"ok": True, **handle(request, send)})
    except (ValueError, OSError, RuntimeError, sqlite3.Error) as error:
        send({"ok": False, "error": str(error)})


if __name__ == "__main__":
    main()
