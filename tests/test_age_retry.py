import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from native import host


VIDEO = "AbCdE_f-123"
WATCH = "https://www.youtube.com/watch?v=" + VIDEO
ERROR = f"ERROR: [youtube] {VIDEO}: "
AGE_ERROR = ERROR + "Sign in to confirm your age. This video may be inappropriate for some users."
BOT_ERROR = ERROR + "Sign in to confirm you’re not a bot. This helps protect our community. Use --cookies-from-browser or --cookies for the authentication."


class AgeRetryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        self.child = root / "課程"
        self.child.mkdir()
        self.request = {"action": "download", "root": str(root), "child": self.child.name,
                        "url": WATCH, "track": True, "ageCookieBrowser": "edge"}
        self.addCleanup(patch.stopall)
        patch.multiple(host, APP_DIR=root, FOLDER_FILE=root / "folders.json").start()
        host.edit_roots("add", str(root))
        patch.object(host.shutil, "which", return_value="/test/yt-dlp").start()
        self.popen = patch.object(host.subprocess, "Popen").start()
        self.events = []

    def attempt(self, *outputs):
        processes = []
        for code, text in outputs:
            launch = MagicMock()
            process = launch.__enter__.return_value
            process.stdin = io.StringIO()
            process.stdout = io.StringIO(text)
            process.wait.return_value = code
            processes.append(launch)
        self.popen.reset_mock()
        self.popen.side_effect = processes
        self.events.clear()
        return host.download(self.request, self.events.append)

    def test_only_retry_authenticates_and_uses_the_same_video_and_folder(self):
        for browser in host.COOKIE_BROWSERS:
            with self.subTest(browser=browser):
                self.request.update(ageCookieBrowser=browser, url=f"https://youtu.be/{VIDEO}?si=unused")
                result = self.attempt((1, AGE_ERROR), (0, 'YDC_TITLE "片名"\n'))
                first, second = self.popen.call_args_list
                self.assertNotIn("--cookies-from-browser", first.args[0])
                self.assertEqual(second.args[0][-4:], ["--cookies-from-browser", browser, "--", WATCH])
                self.assertEqual(first.kwargs["cwd"], second.kwargs["cwd"])
                self.assertEqual(result["folder"], str(self.child))
                self.assertEqual([e["event"] for e in self.events], ["started", "ageRetry", "title"])

    def test_success_and_unrelated_failures_never_load_cookies(self):
        self.attempt((0, f"[youtube] {VIDEO}: This video is age-restricted; some formats may be missing"))
        self.assertNotIn("--cookies-from-browser", self.popen.call_args.args[0])
        for url, diagnostic in [
            (WATCH, ERROR + "Sign in to confirm you're not a bot. Use --cookies-from-browser."),
            (WATCH, ERROR + "Private video. Sign in if you've been granted access."),
            (WATCH, ERROR + "HTTP Error 403: Forbidden"),
            (WATCH, AGE_ERROR.replace(VIDEO, "00000000000")),
            (WATCH, AGE_ERROR.replace("[youtube]", "[generic]")),
            ("https://www.youtube.com.evil.invalid/watch?v=" + VIDEO, AGE_ERROR),
            ("https://www.youtube.com/playlist?list=abc", AGE_ERROR),
            ("https://www.youtube.com/redirect?q=https://example.org", AGE_ERROR),
        ]:
            with self.subTest(url=url, diagnostic=diagnostic):
                self.request["url"] = url
                with self.assertRaises(ValueError):
                    self.attempt((1, diagnostic))
                self.assertEqual(self.popen.call_count, 1)
                self.assertNotIn("--cookies-from-browser", self.popen.call_args.args[0])

    def test_default_off_and_unrecognized_browser(self):
        for value in (None, "", "chrome:arbitrary-path"):
            self.request.pop("ageCookieBrowser", None)
            if value is not None:
                self.request["ageCookieBrowser"] = value
            with self.assertRaisesRegex(ValueError, "選擇能播放"):
                self.attempt((1, AGE_ERROR))
            self.assertEqual(self.popen.call_count, 1)
            self.assertNotIn("--cookies-from-browser", self.popen.call_args.args[0])

    def test_bot_check_uses_its_own_browser_once(self):
        self.request.update(botCookieBrowser="chrome", url=f"https://youtu.be/{VIDEO}?si=unused")
        for diagnostic in (BOT_ERROR, BOT_ERROR.replace("’", "'"), ERROR + "請登入以確認您不是機器人"):
            with self.subTest(diagnostic=diagnostic):
                self.attempt((1, diagnostic), (0, 'YDC_TITLE "片名"\n'))
                first, second = self.popen.call_args_list
                self.assertNotIn("--cookies-from-browser", first.args[0])
                self.assertEqual(second.args[0][-4:], ["--cookies-from-browser", "chrome", "--", WATCH])
                self.assertEqual(second.kwargs["cwd"], self.child)
                self.assertEqual(self.events[1], {"event": "botRetry", "browser": "Chrome"})

        with self.assertRaisesRegex(ValueError, "仍要求真人驗證。請在 Chrome"):
            self.attempt((1, BOT_ERROR), (1, BOT_ERROR))
        self.assertEqual(self.popen.call_count, 2)

    def test_bot_check_requires_explicit_browser_and_matching_video_error(self):
        for value in (None, "", "chrome:arbitrary-path"):
            self.request["botCookieBrowser"] = value
            with self.assertRaisesRegex(ValueError, "設定 → YouTube 登入驗證 → 真人驗證"):
                self.attempt((1, BOT_ERROR))
            self.assertEqual(self.popen.call_count, 1)
        self.request["botCookieBrowser"] = "chrome"
        for url, diagnostic in [
            (WATCH, BOT_ERROR.replace(VIDEO, "00000000000")),
            (WATCH, BOT_ERROR.replace("[youtube]", "[generic]")),
            ("https://example.org/video", BOT_ERROR),
            (WATCH, ERROR + "HTTP Error 403: Forbidden"),
            (WATCH, ERROR + "Private video. Sign in if you've been granted access."),
        ]:
            with self.subTest(url=url, diagnostic=diagnostic):
                self.request["url"] = url
                with self.assertRaises(ValueError):
                    self.attempt((1, diagnostic))
                self.assertEqual(self.popen.call_count, 1)
                self.assertNotIn("--cookies-from-browser", self.popen.call_args.args[0])

    def test_recognizes_age_notice_with_no_formats_but_not_network_error(self):
        notice = f"[youtube] {VIDEO}: This video is age-restricted; some formats may be missing\n"
        self.request["url"] = "https://m.youtube.com/shorts/" + VIDEO
        self.attempt((1, notice + ERROR + "Requested format is not available"), (0, ""))
        self.assertEqual(self.popen.call_count, 2)
        with self.assertRaisesRegex(ValueError, "403"):
            self.attempt((1, notice + ERROR + "HTTP Error 403: Forbidden"))
        self.assertEqual(self.popen.call_count, 1)

    def test_retry_failure_stops_and_offers_actionable_feedback(self):
        for error, hint in [
            (ERROR + "請登入以確認你的年齡", "YouTube 仍要求年齡驗證"),
            ("ERROR: could not find Edge cookies database in /test/profile", "無法使用 Edge"),
            (ERROR + "network failure", "使用 Edge 重試後仍下載失敗"),
        ]:
            with self.subTest(error=error):
                with self.assertRaisesRegex(ValueError, hint):
                    self.attempt((1, AGE_ERROR), (1, error))
                self.assertEqual(self.popen.call_count, 2)
