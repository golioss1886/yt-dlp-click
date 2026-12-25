"""Install the current user's Google Chrome native messaging host."""

import base64
import hashlib
import json
import os
import shlex
import shutil
import sys
import tempfile
from pathlib import Path


PROJECT = Path(__file__).resolve().parents[1]
HOST_NAME = "local.yt_dlp_click"


def write_file(path, data, mode):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(data)
        os.fchmod(tmp.fileno(), mode)
    os.replace(tmp.name, path)


def install():
    support = Path.home() / "Library/Application Support"
    app_dir = support / "yt-dlp-click"
    hosts = support / "Google/Chrome/NativeMessagingHosts"
    manifest = json.loads((PROJECT / "extension/manifest.json").read_text())
    digest = hashlib.sha256(base64.b64decode(manifest["key"])).hexdigest()[:32]
    extension_id = digest.translate(str.maketrans("0123456789abcdef", "abcdefghijklmnop"))

    host = app_dir / "host.py"
    launcher = app_dir / "launch"
    write_file(host, (PROJECT / "native/host.py").read_bytes(), 0o600)
    plugin = Path("plugins/click/yt_dlp_plugins/postprocessor/click_check.py")
    write_file(app_dir / plugin, (PROJECT / "native" / plugin).read_bytes(), 0o600)
    directories = []
    for name in ("yt-dlp", "ffmpeg", "deno", "node"):
        executable = shutil.which(name)
        if executable:
            directories.append(str(Path(executable).parent))
    directories.extend(["/opt/homebrew/bin", "/usr/local/bin", str(Path.home() / ".local/bin"),
                        "/usr/bin", "/bin", "/usr/sbin", "/sbin"])
    path = ":".join(dict.fromkeys(directories))
    script = f"#!/bin/sh\nexport PATH={shlex.quote(path)}\nexec {shlex.quote(sys.executable)} -I {shlex.quote(str(host))}\n"
    write_file(launcher, script.encode(), 0o700)
    registration = {
        "name": HOST_NAME,
        "description": "yt-dlp-click for macOS",
        "path": str(launcher),
        "type": "stdio",
        "allowed_origins": [f"chrome-extension://{extension_id}/"],
    }
    write_file(hosts / (HOST_NAME + ".json"), json.dumps(registration, indent=2).encode(), 0o600)
    print("本機程式已安裝。請在 Chrome 的 chrome://extensions 開啟開發人員模式，")
    print("點「載入未封裝項目」並選擇：", PROJECT / "extension")
    print("接著點 yt-dlp-click 的擴充功能圖示 → 設定，新增下載資料夾。")
    if not shutil.which("yt-dlp"):
        print("尚未找到 yt-dlp。使用 Homebrew 可執行：brew install yt-dlp ffmpeg")


if __name__ == "__main__":
    install()
