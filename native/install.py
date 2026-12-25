"""Install the current user's Google Chrome native messaging host."""

import argparse
import base64
import hashlib
import json
import os
import plistlib
import re
import shlex
import shutil
import struct
import subprocess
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


def tr(zh, en):
    language = os.getenv("LC_ALL") or os.getenv("LC_MESSAGES") or os.getenv("LANG", "")
    return zh if language.lower().startswith("zh") else en


def report(label, detail, ok):
    print(f"  {'✓' if ok else '–'} {label}    {detail}", flush=True)


def check_chrome(minimum):
    for directory in (Path("/Applications"), Path.home() / "Applications"):
        plist = directory / "Google Chrome.app/Contents/Info.plist"
        try:
            version = plistlib.loads(plist.read_bytes())["CFBundleShortVersionString"]
            ok = int(version.split(".")[0]) >= int(minimum)
        except (OSError, KeyError, ValueError, plistlib.InvalidFileException):
            continue
        report("Google Chrome", version if ok else f"{version} → {minimum}+", ok)
        return ok
    report("Google Chrome", tr("請確認安裝位置或安裝", "Check location or install") +
           f" {minimum}+ · https://www.google.com/chrome/", False)
    return False


def dependencies(check_only):
    missing = [name for name in ("yt-dlp", "ffmpeg", "deno") if not shutil.which(name)]
    if missing:
        print(tr("缺少工具，可執行", "Missing tools. Run"), "brew install", *missing)
        if not shutil.which("brew"):
            print(tr("也可手動安裝。Homebrew 官網", "Manual installation is also supported. Homebrew"), "https://brew.sh/")
        elif not check_only and sys.stdin.isatty():
            prompt = tr("用 Homebrew 安裝上列工具？", "Install the listed tools with Homebrew?")
            try:
                accepted = input(prompt + " [y/N] ").strip().lower() in ("y", "yes")
            except EOFError:
                accepted = False
            if accepted:
                result = subprocess.run(["brew", "install", *missing])
                if result.returncode:
                    print(tr("安裝未完成，請查看上方訊息。", "Installation incomplete. See the output above."))
    for name, note in (
        ("yt-dlp", tr("必需", "required")),
        ("ffmpeg", tr("建議安裝以合併影音", "recommended for merging streams")),
        ("deno", tr("建議安裝以支援 YouTube", "recommended for YouTube")),
    ):
        executable = shutil.which(name)
        report(name, executable or note, bool(executable))


def check_youtube(binary, path):
    # Probe the installed yt-dlp (which may use a different Python). With no URL,
    # it prints its environment before exiting with a missing-URL error. Never
    # expose the full debug log, which can include proxy and filesystem details.
    try:
        result = subprocess.run(
            [binary, "--ignore-config", "--no-plugin-dirs", "--color", "never", "--verbose", "--simulate"],
            env={**os.environ, "PATH": path}, stdin=subprocess.DEVNULL, capture_output=True,
            timeout=8, text=True, errors="replace")
        output = result.stderr
    except (OSError, subprocess.TimeoutExpired):
        output = ""
    runtime = re.search(r"(?m)^\[debug\] JS runtimes:.*?\bdeno-([0-9.]+)", output)
    ejs = re.search(r"(?m)^\[debug\] Optional libraries:.*?\byt_dlp_ejs-([0-9.]+)", output)
    unknown = tr("未偵測到", "not detected")
    report("YouTube · Deno", runtime[1] if runtime else unknown, bool(runtime))
    report("YouTube · yt-dlp-ejs", ejs[1] if ejs else unknown, bool(ejs))
    if not (runtime and ejs):
        print(tr("部分 YouTube 影片可能無法下載。請確認 Deno 及 yt-dlp 的 EJS 安裝方式。",
                 "Some YouTube downloads may fail. Check Deno and the EJS setup for your yt-dlp installation."))
        print("  https://github.com/yt-dlp/yt-dlp/wiki/EJS")


def probe(launcher):
    # Exercise the same framed JSON protocol as Chrome without touching the NAS.
    data = b'{"action":"status"}'
    result = subprocess.run([str(launcher)], input=struct.pack("=I", len(data)) + data,
                            capture_output=True, timeout=10, check=True)
    raw = result.stdout
    if len(raw) < 4 or struct.unpack("=I", raw[:4])[0] != len(raw) - 4:
        raise ValueError("Invalid native response")
    return json.loads(raw[4:])


def install(check_only=False):
    support = Path.home() / "Library/Application Support"
    app_dir = support / "yt-dlp-click"
    hosts = support / "Google/Chrome/NativeMessagingHosts"
    manifest = json.loads((PROJECT / "extension/manifest.json").read_text())
    digest = hashlib.sha256(base64.b64decode(manifest["key"])).hexdigest()[:32]
    extension_id = digest.translate(str.maketrans("0123456789abcdef", "abcdefghijklmnop"))

    print("yt-dlp-click  " + manifest["version"] + ("  ·  " + tr("僅檢查", "Check only") if check_only else ""))
    chrome_ok = check_chrome(manifest["minimum_chrome_version"])
    report("Python", sys.version.split()[0], True)
    dependencies(check_only)
    host = app_dir / "host.py"
    launcher = app_dir / "launch"
    plugin = Path("plugins/click/yt_dlp_plugins/postprocessor/click_check.py")
    directories = []
    for name in ("yt-dlp", "ffmpeg", "deno", "node"):
        executable = shutil.which(name)
        if executable:
            directories.append(str(Path(executable).parent))
    directories.extend(["/opt/homebrew/bin", "/usr/local/bin", str(Path.home() / ".local/bin"),
                        "/usr/bin", "/bin", "/usr/sbin", "/sbin"])
    path = ":".join(dict.fromkeys(directories))
    script = f"#!/bin/sh\nexport PATH={shlex.quote(path)}\nexec {shlex.quote(sys.executable)} -I {shlex.quote(str(host))}\n"
    registration = {
        "name": HOST_NAME,
        "description": "yt-dlp-click for macOS",
        "path": str(launcher),
        "type": "stdio",
        "allowed_origins": [f"chrome-extension://{extension_id}/"],
    }
    registration_path = hosts / (HOST_NAME + ".json")
    files = {
        host: (PROJECT / "native/host.py").read_bytes(),
        app_dir / plugin: (PROJECT / "native" / plugin).read_bytes(),
    }
    if not check_only:
        for target, data in files.items():
            write_file(target, data, 0o600)
        write_file(launcher, script.encode(), 0o700)
        write_file(registration_path, json.dumps(registration, indent=2).encode(), 0o600)

    if (not launcher.is_file() or not registration_path.is_file()
            or any(not target.is_file() or target.read_bytes() != data for target, data in files.items())
            or json.loads(registration_path.read_text()) != registration):
        report("Native Messaging", tr("請重新執行 ./install.command", "Run ./install.command"), False)
        return 1
    status = probe(launcher)
    ready = status.get("ok") and status.get("helperVersion") == manifest["version"]
    report("Native Messaging", status.get("helperVersion") if ready else tr("需更新", "Update needed"), ready)
    if not ready or not status.get("binary"):
        print(tr("請確認 yt-dlp 已安裝，再執行 ./install.command",
                 "Check that yt-dlp is installed, then run ./install.command."))
        return 1
    check_youtube(status["binary"], path)
    if not status.get("ffmpeg"):
        print(tr("本機程式找不到 ffmpeg，部分影音無法合併。", "The helper cannot find ffmpeg. Some streams may not merge."))
    if check_only:
        return 0 if chrome_ok else 1
    print(tr("""
下一步
1. 在 Chrome 開啟 chrome://extensions，開啟「開發人員模式」。
2. 按「載入未封裝項目」，選下方資料夾。按 ⇧⌘G 可貼上完整路徑。""",
             """
Next steps
1. Open chrome://extensions and enable Developer mode.
2. Click Load unpacked. Use ⇧⌘G to paste the folder path below."""))
    print("   ", PROJECT / "extension")
    print(tr("3. 在自動開啟的設定頁按「新增資料夾」，接著就能在影片頁按右鍵下載。",
             "3. Click Add folder on the Settings page that opens. Then right-click a video page to download."))
    print(tr("已從此位置載入？只需在擴充功能頁重新載入 yt-dlp-click。",
             "Already loaded from this location? Just reload yt-dlp-click on the extensions page."))
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="Inspect the current installation without changing it")
    try:
        sys.exit(install(parser.parse_args().check))
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        sys.exit(tr("安裝檢查失敗，請重新執行 ./install.command。", "Setup check failed. Run ./install.command again. ") + str(error))
