"""Download official Windows x64 binaries with SHA-256 verification."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import time
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
LIC = ROOT / "licenses"


def get(url, limit=400_000_000):
    request = urllib.request.Request(url, headers={"User-Agent": "VideoDrop-build/1.0"})
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = response.read(limit + 1)
    if len(payload) > limit:
        raise ValueError("Download too large")
    return payload


def release(repo, tag="latest"):
    suffix = "latest" if tag == "latest" else "tags/" + tag
    return json.loads(get(f"https://api.github.com/repos/{repo}/releases/{suffix}", 4_000_000))


def checked_asset(info, name):
    asset = next(a for a in info["assets"] if a["name"] == name)
    data = get(asset["browser_download_url"])
    actual = hashlib.sha256(data).hexdigest()
    expected = (asset.get("digest") or "").removeprefix("sha256:")
    if not expected:
        sums_asset = next((a for a in info["assets"] if a["name"] in {"SHA2-256SUMS", "SHA256SUMS", name + ".sha256sum"}), None)
        if not sums_asset:
            raise ValueError(f"No published SHA-256 for {name}")
        sums = get(sums_asset["browser_download_url"], 100_000).decode()
        for line in sums.splitlines():
            if line.split()[-1].lstrip("*") == name:
                expected = line.split()[0]
                break
        if not expected and len(sums.split()) == 1:
            expected = sums.strip()
    if actual.lower() != expected.lower():
        raise ValueError(f"SHA-256 mismatch for {name}")
    return data, {"url": asset["browser_download_url"], "sha256": actual, "release": info["tag_name"]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--ffmpeg-dir", type=Path, help="Use an existing FFmpeg distribution including LICENSE and README.txt")
    parser.add_argument("--runtime-only", action="store_true", help="Only replace the JS runtime; keep yt-dlp and FFmpeg")
    parser.add_argument("--deno-version", default="latest", help="Deno release tag, or latest")
    args = parser.parse_args()
    TOOLS.mkdir(exist_ok=True)
    LIC.mkdir(exist_ok=True)
    manifest_path = TOOLS / "manifest.json"
    manifest = json.loads(manifest_path.read_text("utf-8")) if args.runtime_only else {}
    if not args.runtime_only:
        print("Fetching yt-dlp release", flush=True)
        info = release("yt-dlp/yt-dlp")
        payload, manifest["yt-dlp"] = checked_asset(info, "yt-dlp.exe")
        (TOOLS / "yt-dlp.exe").write_bytes(payload)
        for name in ("LICENSE", "THIRD_PARTY_LICENSES.txt"):
            (LIC / ("yt-dlp-" + name + ".txt")).write_bytes(get(f"https://raw.githubusercontent.com/yt-dlp/yt-dlp/{info['tag_name']}/{name}"))
    print("Fetching Deno runtime", flush=True)
    deno = release("denoland/deno", args.deno_version)
    payload, manifest["deno"] = checked_asset(deno, "deno-x86_64-pc-windows-msvc.zip")
    candidate = TOOLS / "deno.new.exe"
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        candidate.write_bytes(archive.read("deno.exe"))
    probe = subprocess.run([str(candidate), "eval", "console.log(6*7)"], capture_output=True, text=True,
                           timeout=10, check=True, creationflags=subprocess.CREATE_NO_WINDOW)
    if probe.stdout.strip() != "42":
        raise RuntimeError("Deno failed its JavaScript execution check")
    candidate.replace(TOOLS / "deno.exe")
    (LIC / "Deno-LICENSE.txt").write_bytes(get(f"https://raw.githubusercontent.com/denoland/deno/{deno['tag_name']}/LICENSE.md"))
    # Only obsolete files managed by this script are removed.
    (TOOLS / "qjs.exe").unlink(missing_ok=True)
    (LIC / "QuickJS-LICENSE.txt").unlink(missing_ok=True)
    manifest.pop("quickjs", None)
    manifest.pop("qjs.exe", None)
    if args.runtime_only:
        pass
    elif args.ffmpeg_dir:
        print("Copying supplied FFmpeg distribution", flush=True)
        for name in ("ffmpeg.exe", "ffprobe.exe"):
            source = args.ffmpeg_dir / "bin" / name
            shutil.copyfile(source, TOOLS / name)
        for name in ("LICENSE", "README.txt"):
            shutil.copyfile(args.ffmpeg_dir / name, LIC / ("FFmpeg-" + name + ".txt"))
        version = subprocess.check_output([str(TOOLS / "ffmpeg.exe"), "-version"], creationflags=subprocess.CREATE_NO_WINDOW).decode("utf-8", "replace").splitlines()[0]
        manifest["ffmpeg"] = {"version": version, "source": "https://www.gyan.dev/ffmpeg/builds/", "supplied_distribution": args.ffmpeg_dir.name}
    else:
        print("Fetching FFmpeg release", flush=True)
        ffmpeg = release("yt-dlp/FFmpeg-Builds", "latest")
        payload, manifest["ffmpeg"] = checked_asset(ffmpeg, "ffmpeg-master-latest-win64-gpl.zip")
        with zipfile.ZipFile(io.BytesIO(payload)) as archive:
            for name in ("ffmpeg.exe", "ffprobe.exe"):
                member = next(n for n in archive.namelist() if n.endswith("/bin/" + name))
                (TOOLS / name).write_bytes(archive.read(member))
            for member in archive.namelist():
                if not member.endswith("/") and ("license" in member.lower() or Path(member).name.lower().startswith("readme")):
                    (LIC / ("FFmpeg-" + Path(member).name)).write_bytes(archive.read(member))
    for name in ("yt-dlp.exe", "deno.exe", "ffmpeg.exe", "ffprobe.exe"):
        manifest[name] = {"sha256": hashlib.sha256((TOOLS / name).read_bytes()).hexdigest()}
    (TOOLS / "manifest.json").write_text(json.dumps(manifest, indent=2), "utf-8")
    print("Tools ready", flush=True)


if __name__ == "__main__":
    main()
