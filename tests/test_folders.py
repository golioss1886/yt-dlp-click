import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from native import host


class FolderTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name).resolve()
        self.root = base / "收集 & 收藏"
        self.deep = self.root / "訪談" / "第二季"
        self.deep.mkdir(parents=True)
        self.outside = base / "其他"
        self.outside.mkdir()
        self.addCleanup(patch.stopall)
        patch.multiple(host, APP_DIR=base, FOLDER_FILE=base / "folders.json").start()
        host.edit_roots("add", str(self.root))
        self.request = {"action": "browse", "root": str(self.root), "url": "https://example.org/video"}

    def test_menu_and_config(self):
        (self.root / ".隱藏").mkdir()
        (self.root / "捷徑").symlink_to(self.outside)
        host.edit_roots("add", str(self.root))
        self.assertEqual(host.roots(), [str(self.root)])
        self.assertEqual(host.describe_folder(str(self.root))["children"], ["訪談"])
        host.edit_roots("remove", str(self.root))
        self.assertTrue(self.deep.is_dir())
        self.assertEqual(host.roots(), [])

    def test_browsing_and_cancelling(self):
        for selection in (None, self.deep, self.outside):
            with self.subTest(selection=selection), patch.object(host, "pick_folder", return_value=selection) as picker, \
                    patch.object(host.shutil, "which", return_value="/usr/bin/true"):
                if selection == self.outside:
                    with self.assertRaises(ValueError):
                        host.download(self.request, lambda event: self.fail("started outside root"))
                else:
                    events = []
                    result = host.download(self.request, events.append)
                    if selection is None:
                        self.assertEqual(events, [])
                        self.assertTrue(result["cancelled"])
                    else:
                        self.assertEqual(result["folder"], str(self.deep))
                        self.assertEqual(events, [{"event": "started", "folder": str(self.deep)}])
                picker.assert_called_once_with(self.root)

    def test_stale_child_cannot_redirect_download(self):
        (self.root / "已更換").symlink_to(self.outside)
        self.request.update(action="download", child="已更換")
        with patch.object(host.shutil, "which", return_value="/usr/bin/true"), self.assertRaises(ValueError):
            host.download(self.request, lambda event: self.fail("started outside root"))

    def test_retry_uses_exact_configured_path_and_rejects_missing_or_redirected_paths(self):
        link = self.root / "moved"
        link.symlink_to(self.outside)
        with patch.object(host.shutil, "which", return_value="yt-dlp"), \
                patch.object(host, "transfer", return_value={"saved": 0, "skipped": 1}) as transfer:
            retry = dict(self.request, action="retry", folder=str(self.deep))
            result = host.handle(retry, self.fail)
            self.assertEqual(result["folder"], str(self.deep))
            self.assertEqual(result["skipped"], 1)
            for path in (link, self.root / "gone", self.outside, self.root / ".." / "其他"):
                with self.subTest(path=path), self.assertRaises(ValueError):
                    host.handle(dict(retry, folder=str(path)), self.fail)
            host.edit_roots("remove", str(self.root))
            with self.assertRaises(ValueError):
                host.handle(retry, self.fail)
            transfer.assert_called_once()

    def test_relocate_requires_fresh_selection_and_does_not_add_a_root(self):
        request = dict(self.request, action="relocate", folder=str(self.outside))
        events = []
        with patch.object(host.shutil, "which", return_value="yt-dlp"), \
                patch.object(host, "choose_path", side_effect=[None, self.outside]), \
                patch.object(host, "transfer", return_value={"saved": 1, "skipped": 0}) as transfer:
            self.assertTrue(host.handle(request, events.append)["cancelled"])
            transfer.assert_not_called()
            result = host.handle(request, events.append)
            self.assertEqual(result["folder"], str(self.outside))
            self.assertEqual(events[0]["folder"], str(self.outside))
            self.assertEqual(host.roots(), [str(self.root)])

    def test_only_bilibili_downloads_get_chunk_size(self):
        urls = [
            ("https://bilibili.com/video/BV1EXAMPLE00/", True),
            ("https://WWW.BILIBILI.COM/video/BV1EXAMPLE00/", True),
            ("https://b23.tv/example", True),
            ("https://cdn.bilivideo.com/video.m4s", True),
            ("https://www.youtube.com/watch?v=AbCdE_f-123", False),
            ("https://bilibili.com.example.org/video", False),
            ("https://notbilibili.com/video", False),
            ("https://example.org/?link=https://b23.tv/example", False),
        ]
        with patch.object(host.subprocess, "Popen") as launch, patch.object(host.shutil, "which", return_value="yt-dlp"):
            launch.return_value.__enter__.return_value.wait.return_value = 0
            for url, chunked in urls:
                with self.subTest(url=url):
                    host.download(dict(self.request, action="download", url=url), lambda event: None)
                    args = launch.call_args.args[0]
                    self.assertEqual(args[-2:], ["--", url])
                    if chunked:
                        self.assertEqual(args[-4:-2], ["--http-chunk-size", "4M"])
                    else:
                        self.assertNotIn("--http-chunk-size", args)


if __name__ == "__main__":
    unittest.main()
