import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from native import host


class HistoryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name).resolve()
        self.root = base / "影片"
        self.root.mkdir()
        self.file = self.root / "試播 [1].mp4"
        self.file.touch()
        self.addCleanup(patch.stopall)
        patch.multiple(host, APP_DIR=base, FOLDER_FILE=base / "folders.json").start()
        host.edit_roots("add", str(self.root))

    def test_only_completed_media_in_selected_folder(self):
        outside = self.root.parent / "外部.mp4"
        outside.touch()
        link = self.root / "連結.mp4"
        link.symlink_to(outside)
        other = self.root / "launch.command"
        other.touch()
        for file in (link, other, outside):
            self.assertFalse(host.record_file(self.root, file, "略過"))
        self.assertEqual(host.recent_files(), [])

    def test_legacy_pick_and_play_from_saved_id(self):
        with patch.object(host, "choose_path", return_value=self.file):
            host.import_video()
        saved, = host.recent_files()
        self.assertEqual(saved["title"], self.file.stem)
        with patch.object(host.subprocess, "run", return_value=Mock(returncode=0)) as run:
            host.open_video(saved["id"])
            self.assertEqual(run.call_args.args[0], ["/usr/bin/open", str(self.file)])
            self.file.unlink()
            with self.assertRaisesRegex(ValueError, "找不到"):
                host.open_video(saved["id"])
            run.assert_called_once()

    def test_retention_and_repeat_download(self):
        with patch.object(host, "HISTORY_LIMIT", 2):
            for name in ("A", "B", "A", "C"):
                path = self.root / (name + ".webm")
                path.touch()
                host.record_file(self.root, path, name)
            self.assertEqual([r["title"] for r in host.recent_files()], ["C", "A"])

    def test_reports_title_even_if_destination_scan_fails(self):
        events = []
        with patch.object(host.subprocess, "Popen") as popen, \
                patch.object(host, "check_destination", side_effect=OSError("disk offline")):
            process = popen.return_value.__enter__.return_value
            process.stdout = io.StringIO('YDC_CHECK ["youtube","123","https://example.org","file.mp4","測試標題"]\n')
            with self.assertRaisesRegex(OSError, "disk offline"):
                host.transfer("yt-dlp", self.root, "https://example.org", events.append, True)
        self.assertEqual(events[-1], {"event": "metadata", "title": "測試標題"})

    def test_progress_unknown_size_and_final_path(self):
        stream = ('YDC_TITLE "測試"\n'
                  'YDC_PROGRESS ["downloading",25,0]\n'
                  'YDC_PROGRESS ["downloading",75,100]\n'
                  'YDC_PROGRESS ["finished",100,100]\n'
                  'YDC_FILE ["試播 [1].mp4","測試"]\n')
        with patch.object(host.subprocess, "Popen") as popen:
            process = popen.return_value.__enter__.return_value
            process.stdout = io.StringIO(stream)
            process.wait.return_value = 0
            events = []
            host.transfer("yt-dlp", self.root, "https://example.org/video", events.append, True)
        self.assertEqual([e["event"] for e in events], ["started", "title", "progress", "progress", "progress", "saved"])
        self.assertIsNone(events[2]["percent"])
        self.assertEqual(events[3]["percent"], 75)
        self.assertEqual(events[4]["phase"], "processing")
        self.assertEqual(host.recent_files()[0]["title"], "測試")

    def test_duplicate_survives_rename_and_recent_list_eviction(self):
        source = "verified-source"
        self.file.write_bytes(b"media")
        with patch.object(host, "HISTORY_LIMIT", 1):
            host.record_file(self.root, self.file, "試播", source=source)
            other = self.root / "其他.mp4"
            other.touch()
            host.record_file(self.root, other, "其他")
            renamed = self.file.rename(self.root / "改名了.mp4")
            args = (source, "vimeo", "1", self.file.name)
            self.assertEqual(host.existing_video(self.root, *args), (renamed, False, ""))
            child = self.root / "子資料夾"
            child.mkdir()
            self.assertIsNone(host.existing_video(child, *args)[0])
            renamed.rename(child / renamed.name)
            self.assertIsNone(host.existing_video(self.root, *args)[0])

    def test_old_files_match_by_name_or_youtube_id(self):
        video_id = "aBcDeFghiJK"
        original = self.root / f"舊片名 [{video_id}].webm"
        original.write_bytes(b"media")
        self.assertEqual(host.existing_video(self.root, "new", "youtube", video_id, "新標題.mp4")[:2],
                         (original, True))
        self.assertIsNone(host.existing_video(self.root, "new", "generic", video_id, "新標題.mp4")[0])
        original.rename(original.with_suffix(".f137.mp4"))
        self.assertIsNone(host.existing_video(self.root, "new", "youtube", video_id, "新標題.mp4")[0])

    def test_different_source_same_name_and_stable_notification_target(self):
        self.file.write_bytes(b"media")
        file_id = host.record_file(self.root, self.file, "第一支", source="original")
        self.assertEqual(host.existing_video(self.root, "different", "generic", "1", self.file.name),
                         (None, True, " [different]"))
        before = host.recent_files()
        self.assertEqual(host.record_file(self.root, self.file, "第一支", duplicate_by_name=False), file_id)
        self.assertEqual(before, host.recent_files())
        self.assertEqual(host.duplicate_notice()["id"], file_id)
        host.record_file(self.root, self.file, "第一支", source="original")
        self.assertIsNone(host.duplicate_notice())
