"""Format choices and CLI protocol. No implicit quality fallback."""
from dataclasses import dataclass, replace
import json
import math
import re
from urllib.parse import urlsplit


def valid_url(value: str) -> bool:
    try:
        parsed = urlsplit(value.strip())
        return parsed.scheme in {"http", "https"} and bool(parsed.hostname) and not any(
            ord(c) < 32 for c in value
        )
    except ValueError:
        return False


def size_text(value) -> str:
    if not value or not isinstance(value, (int, float)) or not math.isfinite(value):
        return "размер неизвестен"
    for unit in ("Б", "КБ", "МБ", "ГБ", "ТБ"):
        if value < 1024 or unit == "ТБ":
            return f"{value:.1f} {unit}"
        value /= 1024
    return ""


def codec_name(value: str | None) -> str:
    """Family names for people; profiles and levels remain in the tooltip."""
    value = (value or "").lower()
    for prefixes, name in (
        (("avc1", "avc3", "h264"), "H.264"),
        (("hvc1", "hev1", "hevc", "h265"), "H.265"),
        (("vp09", "vp9"), "VP9"), (("vp08", "vp8"), "VP8"),
        (("av01", "av1"), "AV1"),
        (("mp4a.40", "mp4a.66", "mp4a.67", "mp4a.68", "aac"), "AAC"),
        (("opus", "mp4a.ad"), "Opus"), (("vorbis",), "Vorbis"),
        (("mp3", "mp4a.69", "mp4a.6b"), "MP3"),
        (("ec-3", "eac3"), "Dolby Digital Plus"), (("ac-3", "ac3"), "Dolby Digital"),
        (("flac",), "FLAC"), (("alac",), "ALAC"), (("pcm",), "PCM"),
    ):
        if value.startswith(prefixes):
            return name
    return "кодек не указан" if value in {"", "unknown", "none"} else "другой кодек"


@dataclass(frozen=True)
class Format:
    id: str
    label: str
    has_audio: bool
    height: int = 0
    fps: float = 0
    bitrate: float = 0
    size: float = 0
    ext: str = ""
    vcodec: str = ""
    acodec: str = ""
    details: str = ""


def available_formats(info: dict) -> tuple[list[Format], list[Format]]:
    video, audio = [], []
    for item in info.get("formats") or ([info] if info.get("url") else []):
        if item.get("has_drm") or not item.get("format_id"):
            continue
        vc, ac = item.get("vcodec"), item.get("acodec")
        ext = str(item.get("ext") or "?").upper()
        if ext in {"MHTML", "JPG", "JPEG", "PNG", "WEBP"}:
            continue
        audio_extension = ext in {"M4A", "MP3", "AAC", "OPUS", "OGG", "OGA", "FLAC", "WAV", "ALAC"}
        is_video = vc != "none" and not (vc is None and audio_extension)
        is_audio = ac != "none"
        if not is_video and not is_audio:
            continue
        fid = str(item["format_id"])
        height = int(item.get("height") or 0)
        fps = float(item.get("fps") or 0)
        rate = float(item.get("tbr") or item.get("abr") or 0)
        size = item.get("filesize") or item.get("filesize_approx") or 0
        parts = []
        if is_video:
            parts += [f"{height}p" if height else str(item.get("resolution") or "Видео")]
            if fps:
                parts += [f"{fps:g} кадров/с"]
            parts += [codec_name(vc)]
            dynamic = item.get("dynamic_range")
            if dynamic and dynamic != "SDR":
                parts.append(str(dynamic))
            parts.append(("со встроенным звуком" + (f" {codec_name(ac)}" if ac and ac != "unknown" else ""))
                         if is_audio else "без встроенного звука")
        else:
            parts += [codec_name(ac)]
            if item.get("language"):
                lang = str(item["language"])
                parts.append({"ru": "русский", "en": "английский", "uk": "украинский",
                              "kk": "казахский"}.get(lang.lower(), lang))
            if item.get("audio_channels"):
                channels = item["audio_channels"]
                parts.append({1: "моно", 2: "стерео"}.get(channels, f"{channels} каналов"))
            if rate:
                parts.append(f"{rate:.0f} кбит/с")
        parts.append(("≈ " if not item.get("filesize") and size else "") + size_text(size))
        details = [f"Исходный контейнер: {ext}", f"Кодек видео: {vc or 'не указан'}",
                   f"Кодек звука: {ac or 'не указан'}", f"Битрейт: {rate:g} кбит/с", f"ID: {fid}"]
        for key, title in (("format_note", "Примечание"), ("protocol", "Протокол"),
                           ("language", "Язык"), ("asr", "Частота звука")):
            if item.get(key):
                details.append(f"{title}: {item[key]}")
        fmt = Format(fid, " · ".join(parts), is_audio, height, fps, rate, float(size),
                     ext.lower(), str(vc or ""), str(ac or ""), "\n".join(details))
        (video if is_video else audio).append(fmt)
    # Resolution first; every distinct stream stays visible (codec/FPS/protocol variants too).
    video.sort(key=lambda f: (f.height, f.fps, f.bitrate), reverse=True)
    audio.sort(key=lambda f: f.bitrate, reverse=True)
    # Do not hide format variants that only differ in protocol/profile/bitrate.
    for choices in (video, audio):
        totals = {}
        for fmt in choices:
            totals[fmt.label] = totals.get(fmt.label, 0) + 1
        seen = {}
        for index, fmt in enumerate(choices):
            if totals[fmt.label] > 1:
                seen[fmt.label] = seen.get(fmt.label, 0) + 1
                choices[index] = replace(fmt, label=f"{fmt.label} · вариант {seen[fmt.label]}")
    return video, audio


def exact_selector(video: Format, audio: Format | None) -> str:
    ids = [video.id] if video.has_audio or audio is None else [video.id, audio.id]
    # IDs normally contain digits, letters, underscores and hyphens. Quoted filters
    # also handle IDs containing selector punctuation, without interpreting it as a fallback.
    return "+".join('best*[format_id="' + fid.replace("\\", "\\\\").replace('"', '\\"') + '"]' for fid in ids)


OUTPUT_CONTAINERS = (
    ("auto", "Авто — исходный формат; для отдельных дорожек MKV"),
    ("mp4", "MP4 — без потери качества; совместимость зависит от кодеков"),
    ("mkv", "MKV — без потери качества; широкий выбор кодеков"),
    ("webm", "WebM — без потери качества; VP8 / VP9 / AV1 + Opus / Vorbis"),
)


def container_support(container: str, video: Format | None, audio: Format | None) -> bool | None:
    """False for known WebM incompatibility, None when codec metadata is absent.

    MP4/Matroska muxer support is broader than playback support; the actual muxer
    remains authoritative. This does not claim compatibility with every player.
    """
    if container != "webm" or video is None:
        return True
    vc = video.vcodec.lower()
    ac = video.acodec.lower() if video.has_audio else audio.acodec.lower() if audio else "none"
    unknown = False
    for codec, prefixes in ((vc, ("vp8", "vp9", "vp08", "vp09", "av1", "av01")),
                            (ac, ("opus", "vorbis"))):
        if codec == "none":
            continue
        if codec in {"", "unknown"}:
            unknown = True
        elif not codec.startswith(prefixes):
            return False
    return None if unknown else True


def container_args(container: str) -> list[str]:
    if container not in {item[0] for item in OUTPUT_CONTAINERS}:
        raise ValueError("Неизвестный формат итогового файла")
    # --merge-output-format alone does nothing for an already muxed source.
    # Remux ensures the chosen extension for both single and separate streams.
    if container == "auto":
        return ["--merge-output-format", "mkv"]
    return ["--merge-output-format", container, "--remux-video", container]


PROGRESS_TEMPLATE = 'download:VD_PROGRESS:%(progress)j'
POST_TEMPLATE = 'postprocess:VD_POST:%(progress.status)s'
FILE_TEMPLATE = 'after_move:VD_FILE:%(filepath)j'


def parse_event(line: str):
    for prefix, kind in (("VD_PROGRESS:", "progress"), ("VD_FILE:", "file")):
        if line.startswith(prefix):
            try:
                return kind, json.loads(line[len(prefix):])
            except (ValueError, TypeError):
                return None
    if line.startswith("VD_POST:"):
        return "post", line.partition(":")[2]
    return None


def friendly_error(message: str) -> str:
    # Verbose diagnostics contain --cookies and other command options even when
    # unrelated to the error. Classify only the actual messages.
    lower = "\n".join(line for line in message.lower().splitlines()
                      if not line.startswith("[debug]") and not line.startswith("file \""))
    if "файл cookies" in lower or "формат cookies" in lower:
        return message
    if "requested format is not available" in lower:
        return "Выбранный формат больше недоступен. Обновите список качеств и выберите заново."
    if "not a bot" in lower or "too many requests" in lower:
        return "Сайт ограничил запросы с этого подключения. Попробуйте позже или с другого подключения."
    if any(s in lower for s in ("sign in", "login", "cookies", "private video", "members-only")):
        return "Сайт требует вход в аккаунт или ограничивает доступ к этому видео."
    if "unsupported url" in lower:
        return "Эта ссылка не поддерживается. Проверьте адрес страницы с видео."
    if any(s in lower for s in ("no space", "disk full", "errno 28", "winerror 112")):
        return "Недостаточно свободного места в выбранной папке."
    if any(s in lower for s in ("permission denied", "access is denied", "winerror 5")):
        return "Нет доступа к выбранной папке. Выберите другую."
    if "postprocessing:" in lower or "conversion failed" in lower:
        if any(s in lower for s in ("not supported in container", "could not find tag", "only vp8 or vp9 or av1",
                                    "not currently supported", "codec not supported")):
            return "Выбранный формат файла не поддерживает эти дорожки. Выберите MKV или другие дорожки."
        return "Не удалось обработать или объединить загруженные потоки. Причина FFmpeg — в подробностях и журнале."
    if any(s in lower for s in ("timed out", "timeout", "unable to download", "getaddrinfo", "connection", "http error 403", "http error 429")):
        return "Не удалось получить данные с сайта. Проверьте подключение и доступность видео."
    if any(s in lower for s in ("unavailable", "not available", "has been removed", "404")):
        return "Видео недоступно или удалено."
    return "Не удалось выполнить операцию. Откройте подробности ошибки."


def display_text(value: str) -> str:
    """Keep implementation names out of the product UI, including diagnostics."""
    return re.sub(r"yt[-_]dlp(?:\.exe)?", "компонент загрузки", str(value), flags=re.I)
