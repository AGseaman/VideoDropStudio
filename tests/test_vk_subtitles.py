"""Exercise the real bundled engine against VK payloads, without network access."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import textwrap
import unittest


ROOT = Path(__file__).resolve().parent.parent

# Only the source of VK metadata is replaced. The installed engine's real VK
# extractor parses the payload and builds streams/subtitles, including the
# previously crashing title.split call.
FIXTURE = '''
import json
from yt_dlp.extractor.common import InfoExtractor

class VKSubtitleFixtureIE(InfoExtractor):
    _VALID_URL = r'https://vk-fixture.invalid/(?P<id>subtitles|plain)'

    def _real_extract(self, url):
        from yt_dlp.extractor.vk import VKIE
        data = {'md_title': 'VK subtitle regression', 'date': 1700000000,
                'url360': 'https://media.invalid/movie.mp4'}
        if self._match_id(url) == 'subtitles':
            data['subs'] = [
                {'title': None, 'lang': 'ru', 'url': 'https://media.invalid/ru.srt'},
                {'title': 'English.vtt', 'lang': 'en', 'url': 'https://media.invalid/en.vtt'},
                {'lang': 'de', 'url': 'https://media.invalid/de.srt'},
            ]
        payload = [0, '<html></html>', {'player': {'params': [data]}}]
        ie = VKIE(self._downloader)
        ie._download_payload = lambda *args, **kwargs: ie._parse_json(json.dumps(payload), '-1_2')
        return ie._real_extract('https://vk.com/video-1_2')
'''


class VKSubtitleTests(unittest.TestCase):
    def extract(self, case):
        with tempfile.TemporaryDirectory(prefix="vk-fixture-") as tmp:
            module = Path(tmp) / "fixture" / "yt_dlp_plugins" / "extractor" / "vk_fixture.py"
            module.parent.mkdir(parents=True)
            module.write_text(textwrap.dedent(FIXTURE), "utf-8")
            env = os.environ.copy()
            env.pop("YTDLP_NO_PLUGINS", None)
            result = subprocess.run([str(ROOT / "tools" / "yt-dlp.exe"),
                "--ignore-config", "--no-update", "--no-plugin-dirs",
                "--plugin-dirs", str(ROOT / "plugins"), "--plugin-dirs", tmp,
                "--no-js-runtimes", "--encoding", "utf-8", "--skip-download", "--dump-single-json",
                "--", f"https://vk-fixture.invalid/{case}"],
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=25,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0, env=env)
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads(result.stdout)

    def test_null_title_does_not_block_video_and_valid_subtitles_are_preserved(self):
        info = self.extract("subtitles")
        self.assertEqual(info["id"], "-1_2")
        self.assertEqual(info["formats"][0]["url"], "https://media.invalid/movie.mp4")
        self.assertEqual(info["subtitles"], {
            "ru": [{"ext": "srt", "url": "https://media.invalid/ru.srt"}],
            "en": [{"ext": "vtt", "url": "https://media.invalid/en.vtt"}],
            "de": [{"ext": "srt", "url": "https://media.invalid/de.srt"}],
        })

    def test_vk_video_without_subtitles_keeps_its_stream(self):
        info = self.extract("plain")
        self.assertEqual(info["formats"][0]["url"], "https://media.invalid/movie.mp4")
        self.assertEqual(info["subtitles"], {})


if __name__ == "__main__":
    unittest.main()
