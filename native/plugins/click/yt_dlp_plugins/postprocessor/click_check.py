"""Ask the native host about each resolved video before yt-dlp selects its streams."""

import json
import sys

from yt_dlp.postprocessor.common import PostProcessor


class ClickCheckPP(PostProcessor):
    def run(self, info):
        if info.get("_type", "video") != "video":
            return [], info
        # Use yt-dlp's own filename sanitization. The extension is not known yet.
        name = self._downloader.prepare_filename(dict(info, ext="mp4"))
        fields = [info["extractor_key"], info["id"], info.get("webpage_url"), name, info.get("title")]
        print("YDC_CHECK " + json.dumps(fields), flush=True)
        decision = json.loads(sys.stdin.readline())
        info["ydc_existing"] = decision["skip"]
        info["ydc_suffix"] = decision["suffix"]
        return [], info
