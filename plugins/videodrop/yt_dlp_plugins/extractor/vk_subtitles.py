"""Keep VK videos usable when an optional subtitle title is null."""

from yt_dlp.extractor.vk import VKIE


def _normalise_subtitles(value):
    # VK returns player data both inside al_video's JSON payload and directly
    # as playerParams in embeds. Preserve every stream and subtitle URL.
    if isinstance(value, dict):
        subtitles = value.get("subs")
        if isinstance(subtitles, list):
            for subtitle in subtitles:
                if isinstance(subtitle, dict) and not isinstance(subtitle.get("title"), str):
                    # Match the upstream default for an absent title. dict.get's
                    # default does not cover an explicitly null JSON value.
                    subtitle["title"] = ".srt"
        for child in value.values():
            _normalise_subtitles(child)
    elif isinstance(value, list):
        for child in value:
            _normalise_subtitles(child)


class VKSubtitlesIE(VKIE, plugin_name="videodrop-subtitles"):
    def _parse_json(self, *args, **kwargs):
        result = super()._parse_json(*args, **kwargs)
        _normalise_subtitles(result)
        return result
