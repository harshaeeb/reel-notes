"""
Reel Notes - Download Facebook/Instagram reels, transcribe, and save as markdown notes.
Usage:
    python reel_notes.py <url>                  # single reel
    python reel_notes.py urls.txt               # batch from text file (one URL per line)
"""

import sys
import os
import subprocess
import textwrap
from pathlib import Path
from datetime import datetime

# Fix Windows console Unicode issues
if sys.stdout.encoding != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
if sys.stderr.encoding != 'utf-8':
    sys.stderr.reconfigure(encoding='utf-8', errors='replace')

# ── Config ──────────────────────────────────────────────────────────────────
OUTPUT_DIR = Path("notes")
AUDIO_DIR  = Path("audio")
WHISPER_MODEL = "medium"   # tiny / base / small / medium / large
# ─────────────────────────────────────────────────────────────────────────────


def ensure_deps():
    for pkg in ("yt_dlp", "whisper"):
        try:
            __import__(pkg)
        except ImportError:
            print(f"Installing {pkg}...")
            subprocess.check_call([sys.executable, "-m", "pip", "install",
                                   "yt-dlp" if pkg == "yt_dlp" else "openai-whisper"])


def download_audio(url: str, out_dir: Path) -> Path:
    import yt_dlp
    out_dir.mkdir(parents=True, exist_ok=True)
    safe_name = "%(title).60s_%(id)s"
    opts = {
        "format": "bestaudio/best",
        "outtmpl": str(out_dir / f"{safe_name}.%(ext)s"),
        "postprocessors": [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": "mp3",
            "preferredquality": "128",
        }],
        "quiet": False,
        "no_warnings": False,
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
        title = info.get("title", "untitled")
        video_id = info.get("id", "unknown")

    # find the downloaded mp3
    matches = list(out_dir.glob(f"*{video_id}*.mp3"))
    if not matches:
        matches = sorted(out_dir.glob("*.mp3"), key=os.path.getmtime, reverse=True)
    audio_path = matches[0]
    return audio_path, title


def transcribe(audio_path: Path, model_name: str) -> str:
    import whisper
    print(f"Transcribing {audio_path.name} with Whisper [{model_name}]...")
    model = whisper.load_model(model_name)
    result = model.transcribe(str(audio_path), fp16=False)
    return result["text"].strip()


def format_notes(title: str, url: str, transcript: str) -> str:
    date = datetime.now().strftime("%Y-%m-%d %H:%M")
    wrapped = "\n".join(textwrap.fill(line, width=100) for line in transcript.splitlines())
    return f"""# {title}

**Source:** {url}
**Saved:** {date}

---

## Transcript

{wrapped}

---

## My Notes

> _(Add your notes here)_

"""


def process(url: str):
    url = url.strip()
    if not url:
        return

    print(f"\n{'='*60}")
    print(f"Processing: {url}")
    print('='*60)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)

    audio_path, title = download_audio(url, AUDIO_DIR)
    print(f"Downloaded: {audio_path.name}")

    transcript = transcribe(audio_path, WHISPER_MODEL)

    notes_md = format_notes(title, url, transcript)

    safe_title = "".join(c if c.isalnum() or c in " -_" else "_" for c in title)[:60].strip()
    out_file = OUTPUT_DIR / f"{safe_title}.md"
    out_file.write_text(notes_md, encoding="utf-8")

    print(f"\nSaved notes -> {out_file}")
    print("\n--- Transcript preview ---")
    print(transcript[:500] + ("..." if len(transcript) > 500 else ""))


def main():
    ensure_deps()

    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    arg = sys.argv[1]

    # batch mode: text file of URLs
    if arg.endswith(".txt") and Path(arg).exists():
        urls = Path(arg).read_text(encoding="utf-8").splitlines()
        for url in urls:
            url = url.strip()
            if url and not url.startswith("#"):
                try:
                    process(url)
                except Exception as e:
                    print(f"[ERROR] {url}: {e}")
    else:
        process(arg)


if __name__ == "__main__":
    main()
