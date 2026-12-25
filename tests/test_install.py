import contextlib
import io
import json
import os
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from native import install


class SetupTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="yt click ")
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.support = self.home / "Library/Application Support"
        self.app = self.support / "yt-dlp-click"
        self.bin = self.home / "tools"
        self.bin.mkdir()
        for name in ("yt-dlp", "ffmpeg", "deno"):
            tool = self.bin / name
            tool.write_text("#!/bin/sh\nexit 1\n")
            tool.chmod(0o700)
        self.addCleanup(patch.stopall)
        patch.dict(os.environ, HOME=str(self.home), PATH=str(self.bin)).start()
        patch.object(install, "check_chrome", return_value=True).start()
        self.output = io.StringIO()
        redirect = contextlib.redirect_stdout(self.output)
        redirect.__enter__()
        self.addCleanup(redirect.__exit__, None, None, None)

    def test_install_and_read_only_probe_preserve_user_files(self):
        self.assertEqual(install.install(check_only=True), 1)
        self.assertFalse(self.support.exists())
        self.assertEqual(install.install(), 0)
        (self.app / "folders.json").write_text('["/example"]')
        (self.app / "history.sqlite3").write_bytes(b"test")
        before = {p: p.stat().st_mtime_ns for p in self.support.rglob("*")}
        self.assertEqual(install.install(check_only=True), 0)
        self.assertEqual(before, {p: p.stat().st_mtime_ns for p in self.support.rglob("*")})
        self.assertEqual(install.install(), 0)
        self.assertEqual((self.app / "folders.json").read_text(), '["/example"]')
        self.assertEqual((self.app / "history.sqlite3").read_bytes(), b"test")
        self.assertEqual(install.probe(self.app / "launch")["binary"], str(self.bin / "yt-dlp"))
        (self.app / "host.py").write_text("# old version")
        self.assertEqual(install.install(check_only=True), 1)

    def test_only_install_missing_tools_after_explicit_opt_in(self):
        (self.bin / "ffmpeg").unlink()
        (self.bin / "brew").touch(mode=0o700)
        with patch.object(install.sys.stdin, "isatty", return_value=True), \
                patch("builtins.input", side_effect=["n", "y"]) as ask, \
                patch.object(install.subprocess, "run") as run:
            install.dependencies(True)
            ask.assert_not_called()
            install.dependencies(False)
            run.assert_not_called()
            install.dependencies(False)
            run.assert_called_once_with(["brew", "install", "ffmpeg"])

    def test_youtube_check_reports_versions_without_exposing_debug_logs(self):
        with patch.object(install.subprocess, "run") as run:
            run.return_value.stderr = ("[debug] Proxy map: private-value\n"
                                       "[debug] JS runtimes: deno-2.7.3\n"
                                       "[debug] Optional libraries: certifi-1, yt_dlp_ejs-0.8.0\n")
            install.check_youtube("/bin/yt-dlp", str(self.bin))
            self.assertIn("2.7.3", self.output.getvalue())
            self.assertIn("0.8.0", self.output.getvalue())
            self.assertNotIn("private-value", self.output.getvalue())
            self.assertNotIn("--cookies-from-browser", run.call_args.args[0])
            run.side_effect = subprocess.TimeoutExpired("yt-dlp", 8)
            install.check_youtube("/bin/yt-dlp", str(self.bin))
            self.assertIn("wiki/EJS", self.output.getvalue())

    def test_native_retry_round_trip_with_duplicate_detection(self):
        tool = self.bin / "yt-dlp"
        tool.write_text("""#!/bin/sh
case "$*" in *--simulate*) exit 2 ;; esac
echo 'YDC_CHECK ["youtube","AbCdE_f-123","https://example.org","Demo [AbCdE_f-123].mp4","Demo"]'
read -r decision
case "$decision" in
    *true*) exit 0 ;;
esac
echo 'YDC_TITLE "Demo"'
echo demo > 'Demo [AbCdE_f-123].mp4'
echo 'YDC_FILE ["Demo [AbCdE_f-123].mp4","Demo"]'
""")
        self.assertEqual(install.install(), 0)
        folder = self.home / "Videos/Series/01"
        folder.mkdir(parents=True)
        (self.app / "folders.json").write_text(json.dumps([str(self.home / "Videos")]))
        data = json.dumps(dict(action="retry", folder=str(folder), url="https://example.org", track=True)).encode()
        for saved, skipped in [(1, 0), (0, 1)]:
            result = subprocess.run([str(self.app / "launch")], input=struct.pack("=I", len(data)) + data,
                                    capture_output=True, check=True, timeout=10)
            stream = io.BytesIO(result.stdout)
            replies = []
            while header := stream.read(4):
                replies.append(json.loads(stream.read(struct.unpack("=I", header)[0])))
            self.assertEqual(replies[-1], dict(ok=True, folder=str(folder), saved=saved, skipped=skipped))
