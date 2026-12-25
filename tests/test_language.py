import unittest
from unittest.mock import patch

from native import host


class LanguageTests(unittest.TestCase):
    def test_request_language_and_legacy_default(self):
        with patch.object(host, "roots", return_value=["/example/offline"]), \
                patch.object(host.Path, "is_dir", return_value=False):
            for settings, phrase in [({"language": "en"}, "Folder not found"),
                                     ({"language": "zh-TW"}, "找不到原本的資料夾"),
                                     ({}, "找不到原本的資料夾")]:
                with self.assertRaisesRegex(ValueError, phrase):
                    host.handle({"action": "download", "root": "/example/offline", **settings}, None)

    def test_picker_prompt_is_a_separate_argument(self):
        with patch.object(host.subprocess, "run") as run:
            run.return_value.returncode = 0
            run.return_value.stdout = ""
            for lang, phrase in [("en", "Choose a folder"), ("zh-TW", "選擇要加入")]:
                result = host.handle({"action": "add", "language": lang}, None)
                self.assertTrue(result["cancelled"])
                args = run.call_args.args[0]
                self.assertEqual(args[2], host.PICK_FOLDER)
                self.assertTrue(args[3].startswith(phrase))
