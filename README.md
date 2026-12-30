# Video Drop Studio

Windows 10/11 x64 desktop interface for yt-dlp. Russian UI, explicit stream choices,
parallel downloads (1–6, default 3), individual folders, cancellation and checked
yt-dlp updates and optional cookie files. YouTube and VK Video are the priority sites;
all other extractors are passed through to yt-dlp without a site allowlist.

## Run from source (PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-desktop.txt
.\.venv\Scripts\python.exe scripts\prepare_tools.py
.\.venv\Scripts\python.exe launch_app.py
```

Alternatively reuse a complete local FFmpeg distribution with its licenses:

```powershell
.\.venv\Scripts\python.exe scripts\prepare_tools.py --ffmpeg-dir 'C:\Program Files\ffmpeg-7.1-essentials_build'
```

The tool script fetches official yt-dlp and Deno release assets and verifies SHA-256.
When `--ffmpeg-dir` is omitted it fetches the yt-dlp FFmpeg build. The build used for
the initial archive reuses the installed Gyan 7.1 essentials distribution.

## Build the archive

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe scripts\smoke_local.py
.\.venv\Scripts\python.exe scripts\build_windows.py
```

Output: `dist/VideoDropStudio-Windows-x64.zip`. The builder only includes the compiled
app, explicit tools, licenses, instructions and an allowlist of app source files.
It never includes existing scripts, cookies, virtual environments or local settings.
The build isolates DLL search paths from unrelated developer tools and launches the
compiled app offline, with Python and FFmpeg removed from PATH, before making the ZIP.

## Behavior

- Probe at most two links at a time. Downloads automatically run up to three at a
  time. Each card freezes its format, audio and destination when queued.
- Each distinct non-DRM video format remains selectable, with resolution, FPS,
  short codec-family names and size. Full codec strings, bitrate, protocol and IDs
  are in tooltips. Identically labelled variants get display numbers; exact IDs
  remain separate. Audio streams have their own picker.
  Unknown codec/size metadata is preserved as unknown rather than hiding formats.
- The CLI receives exact format-ID filters, without fallback or recoding.
  The per-card output picker offers Auto, MP4, MKV and WebM. Auto merges separate
  streams into MKV and leaves single streams in their source container. Explicit
  outputs use both merge and remux options, so a single muxed source also gets the
  selected container. No recoding or format fallback is enabled. Known-incompatible
  WebM combinations are disabled; unknown codecs and MP4 playback limitations are
  explained in the UI. Audio-only mode saves the original stream, not an MP3 conversion.
- Progress describes the current stream; separate audio starts a new progress stage.
  Postprocessing is indeterminate. Unknown-length streams remain indeterminate.
- Each task creates its own random staging directory inside its destination.
  Only a completed file is published, using a no-overwrite rename on Windows.
  Duplicate names receive a numbered suffix, including between parallel tasks.
- Windows Job Objects stop yt-dlp and all inherited subprocesses on cancellation
  or application exit. On orderly cancellation the task's staging directory is removed.
  A system crash/power loss can leave `.videodrop-*` directories; they can be deleted
  manually after checking no downloads are active.
- A per-user QLockFile prevents simultaneous app instances/update races.
- On startup, the bundled yt-dlp is seeded into `%LOCALAPPDATA%/VideoDropStudio/engine`
  if needed. Updates use the official stable release API over HTTPS, SHA-256
  verification, a version check and atomic replacement. The previous exe is retained.
  Failure leaves the previous version usable; rate limits or offline starts are allowed.
- Only the bundled `plugins/videodrop` compatibility plugin is enabled. It fills
  null VK subtitle titles with the extractor's default so optional subtitle
  metadata cannot prevent video extraction. Streams, URLs and named subtitle
  formats are preserved. External/user plugin directories remain disabled.
- FFmpeg/Deno and GUI updates are delivered in a replacement archive. The queue is
  session-only. Settings and logs are per-user. Logs start fresh after acquiring
  the single-instance lock, including clearing rotated parts. Logs survive normal
  exit for diagnosis; the next launch replaces them. `VIDEODROP_DATA_DIR` can
  override the state directory for isolated tests.
- Existing user scripts remain separate. Cookies are opt-in through the file picker.
  Only the selected path and enabled flag are saved. Each probe/download gets its
  own temporary copy, deleted after completion/cancellation; the original is never
  changed. No cookies or user settings are included in the archive.
- Each probe/download first uses the selected cookie file. Site/request failures
  and unreadable cookie files trigger one fresh anonymous attempt with identical
  format selection. Each attempt cleans its own process tree and staging directory.
  Cancellation, local file failures and postprocessing failures do not cause retry.
  Status messages show fallback; both failure reasons are retained for diagnosis.

There is no promise that every site or video works: restrictions, authentication,
network access and upstream extractor changes still apply. Playlists/channels are
rejected; a video URL containing a playlist parameter remains a single-video task.

To build and check an update while the current app is open, pass
`--dist-dir dist/staged` to `scripts/build_windows.py`. This creates a separate
application and archive without replacing the running executable.

## Compact interface

Each video starts as a compact row. Mode, quality, progress and download controls
remain visible. Expand Settings (Настройки) for the audio stream, output container,
compatibility notes and individual destination. Collapsing keeps every selection.
The title tooltip shows its full text. Cookies, update checks and the session log
remain available; the cookie guide follows the same visual theme.

Offline UI checks: scripts/smoke_layout.py, scripts/smoke_dropdowns.py and
scripts/smoke_cookies_help.py.


## Studio interface

Video Drop Studio stores its settings, logs, engine and single-instance lock under
%LOCALAPPDATA%/VideoDropStudio. The source and build tools use the local .venv
environment described above.

The sidebar filters the session queue: All, In progress, Completed. Search matches
titles and URLs. Download all applies to visible, ready tasks. The counter panels
show current session totals, active analysis/download operations and completed files.
The queue remains session-only. Cookies opens a dedicated settings window.
The sidebar's How it works button opens a short three-step app guide; cookie-export
instructions remain accessible from the Cookies window and the app guide.

Window layout adapts to smaller screens: the navigation collapses to icons,
illustration and summary panels hide when space is needed. Tools remain accessible.
Vector artwork and icons are drawn locally with Qt; no external assets or services
are required by the design. Build output: dist/VideoDropStudio/VideoDropStudio.exe.
