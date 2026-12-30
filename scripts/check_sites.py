"""Optional public-site smoke check; never uses cookies or accounts."""
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("VIDEODROP_DATA_DIR", str(ROOT / ".smoke" / "site-state"))
from videodrop.formats import available_formats
from videodrop.runtime import common_args, seed_engine


def main():
    seed_engine()
    urls = sys.argv[1:] or ["https://www.youtube.com/watch?v=jNQXAC9IVRw"]
    results = []
    for url in urls:
        print("Checking " + url, flush=True)
        try:
            proc = subprocess.run(common_args() + ["--dump-single-json", "--skip-download", "--", url],
                capture_output=True, encoding="utf-8", errors="replace", timeout=150,
                creationflags=subprocess.CREATE_NO_WINDOW)
            if proc.returncode:
                results.append({"url": url, "ok": False, "error": proc.stderr[-2500:]})
            else:
                info = json.loads(proc.stdout)
                videos, audio = available_formats(info)
                results.append({"url": url, "ok": bool(videos), "video_formats": len(videos), "audio_formats": len(audio)})
        except Exception as exc:
            results.append({"url": url, "ok": False, "error": str(exc)})
        print(json.dumps(results[-1], ensure_ascii=False), flush=True)
    (ROOT / ".smoke" / "sites.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), "utf-8")


if __name__ == "__main__":
    main()
