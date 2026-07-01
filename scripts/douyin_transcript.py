from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any
from urllib.request import Request, urlopen

from douyin_core import (
    extract_douyin_urls,
    make_video_key,
    normalize_metadata,
    render_markdown,
)


MOBILE_UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_2 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
)


def read_inputs(args: argparse.Namespace) -> list[str]:
    chunks: list[str] = []
    chunks.extend(args.url or [])
    if args.input:
        chunks.append(Path(args.input).read_text(encoding="utf-8"))

    urls: list[str] = []
    for chunk in chunks:
        extracted = extract_douyin_urls(chunk)
        if extracted:
            urls.extend(extracted)
        elif chunk.strip():
            urls.append(chunk.strip())

    deduped: list[str] = []
    seen: set[str] = set()
    for url in urls:
        if url not in seen:
            deduped.append(url)
            seen.add(url)
    return deduped


def resolve_redirect(url: str) -> str:
    if "v.douyin.com" not in url.lower():
        return url
    req = Request(url, headers={"User-Agent": MOBILE_UA})
    with urlopen(req, timeout=15) as response:
        return response.geturl()


def run_command(command: list[str], *, timeout: int = 600) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        timeout=timeout,
    )


def build_ytdlp_command(*args: str) -> list[str]:
    executable = shutil.which("yt-dlp")
    if executable:
        return [executable, *args]
    return [sys.executable, "-m", "yt_dlp", *args]


def load_fixture_metadata(path: str | None) -> dict[str, Any]:
    if not path:
        return {}
    return json.loads(Path(path).read_text(encoding="utf-8"))


def extract_with_ytdlp(url: str, media_dir: Path) -> tuple[dict[str, Any], Path | None, str | None]:
    probe = run_command(build_ytdlp_command("--version"), timeout=30)
    if probe.returncode != 0:
        return {}, None, "yt-dlp is not installed. Install it with: python -m pip install -U yt-dlp"

    info_result = run_command(build_ytdlp_command("--dump-single-json", "--no-warnings", url), timeout=120)
    if info_result.returncode != 0:
        return {}, None, f"yt-dlp metadata failed: {info_result.stderr.strip()}"

    try:
        metadata = json.loads(info_result.stdout)
    except json.JSONDecodeError as exc:
        return {}, None, f"yt-dlp returned invalid JSON: {exc}"

    output_template = str(media_dir / "source.%(ext)s")
    download_result = run_command(
        build_ytdlp_command(
            "--no-playlist",
            "-f",
            "ba/b",
            "--print",
            "after_move:filepath",
            "-o",
            output_template,
            url,
        ),
        timeout=900,
    )
    if download_result.returncode != 0:
        return metadata, None, f"yt-dlp download failed: {download_result.stderr.strip()}"

    candidates = [Path(line.strip()) for line in download_result.stdout.splitlines() if line.strip()]
    media_path = next((path for path in reversed(candidates) if path.exists()), None)
    if not media_path:
        existing = sorted(media_dir.glob("source.*"))
        media_path = existing[0] if existing else None
    return metadata, media_path, None if media_path else "yt-dlp completed but no media file was found"


def find_ffmpeg() -> str | None:
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg:
        return ffmpeg
    try:
        import imageio_ffmpeg  # type: ignore

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def extract_audio(media_path: Path, audio_path: Path) -> str | None:
    if not media_path:
        return "No media file is available for audio extraction."
    ffmpeg = find_ffmpeg()
    if not ffmpeg:
        return "ffmpeg is not installed. Install ffmpeg or imageio-ffmpeg and rerun audio extraction."
    result = run_command(
        [
            ffmpeg,
            "-y",
            "-i",
            str(media_path),
            "-vn",
            "-ac",
            "1",
            "-ar",
            "16000",
            str(audio_path),
        ],
        timeout=900,
    )
    if result.returncode != 0:
        return f"ffmpeg failed: {result.stderr.strip()}"
    return None


def transcribe_faster_whisper(audio_path: Path, model_size: str) -> tuple[str, list[dict[str, Any]], str | None]:
    if not audio_path.exists():
        return "", [], "Audio file is missing."
    try:
        from faster_whisper import WhisperModel  # type: ignore
    except Exception as exc:  # pragma: no cover - depends on optional local install
        return "", [], f"faster-whisper is not available: {exc}"

    try:
        model = WhisperModel(model_size, device="auto", compute_type="auto")
        segments, info = model.transcribe(str(audio_path), language="zh")
        rows = [
            {"start": float(segment.start), "end": float(segment.end), "text": segment.text.strip()}
            for segment in segments
        ]
        text = "\n".join(row["text"] for row in rows if row["text"])
        rows.insert(0, {"language": getattr(info, "language", ""), "duration": getattr(info, "duration", "")})
        return text, rows, None
    except Exception as exc:  # pragma: no cover - model/runtime dependent
        return "", [], f"faster-whisper transcription failed: {exc}"


def write_json(path: Path, payload: Any) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def process_url(url: str, args: argparse.Namespace) -> dict[str, Any]:
    output_root = Path(args.output).resolve()
    source_url = url
    warnings: list[str] = []
    resolved_url = source_url
    try:
        resolved_url = resolve_redirect(source_url)
    except Exception as exc:
        warnings.append(f"Could not resolve short URL: {exc}")

    fixture_metadata = load_fixture_metadata(args.fixture_metadata)
    metadata_raw: dict[str, Any] = dict(fixture_metadata)
    media_path: Path | None = Path(args.media).resolve() if args.media else None
    transcript_text = args.fixture_transcript or ""
    segments: list[dict[str, Any]] = []
    asr_backend = "fixture" if args.fixture_transcript else args.asr_backend

    placeholder_metadata = normalize_metadata(
        {**metadata_raw, "webpage_url": resolved_url},
        source_url,
    )
    archive_dir = output_root / "douyin" / make_video_key(placeholder_metadata, resolved_url)
    media_dir = archive_dir / "media"
    media_dir.mkdir(parents=True, exist_ok=True)

    if media_path and media_path.exists():
        copied = media_dir / f"source{media_path.suffix.lower() or '.mp4'}"
        if media_path.resolve() != copied.resolve():
            shutil.copy2(media_path, copied)
        media_path = copied
    elif not args.fixture_transcript and args.download_backend in {"auto", "yt-dlp"}:
        ytdlp_metadata, downloaded_media, warning = extract_with_ytdlp(resolved_url, media_dir)
        metadata_raw.update(ytdlp_metadata)
        media_path = downloaded_media
        if warning:
            warnings.append(warning)

    audio_path: Path | None = None
    if media_path and media_path.exists():
        if media_path.suffix.lower() in {".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg"}:
            audio_path = media_path
        else:
            audio_path = media_dir / "audio.wav"
            warning = extract_audio(media_path, audio_path)
            if warning:
                warnings.append(warning)
                audio_path = None

    if not transcript_text and audio_path and args.asr_backend in {"auto", "faster-whisper"}:
        transcript_text, segments, warning = transcribe_faster_whisper(audio_path, args.model_size)
        asr_backend = "faster-whisper"
        if warning:
            warnings.append(warning)
    elif not transcript_text and not audio_path:
        warnings.append("No transcript was produced because no audio file is available.")

    metadata = normalize_metadata({**metadata_raw, "webpage_url": resolved_url}, source_url)
    transcript_payload = {
        "text": transcript_text,
        "segments": segments,
        "asr_backend": asr_backend,
        "warnings": warnings,
    }
    markdown = render_markdown(
        metadata=metadata,
        transcript_text=transcript_text,
        media_path=media_path,
        audio_path=audio_path,
        asr_backend=asr_backend,
        notes=args.notes or "\n".join(warnings),
    )

    write_json(archive_dir / "metadata.json", metadata)
    write_json(archive_dir / "transcript.json", transcript_payload)
    (archive_dir / "transcript.md").write_text(markdown, encoding="utf-8")

    return {
        "source_url": source_url,
        "resolved_url": resolved_url,
        "archive_dir": str(archive_dir),
        "metadata": str(archive_dir / "metadata.json"),
        "transcript_json": str(archive_dir / "transcript.json"),
        "transcript_md": str(archive_dir / "transcript.md"),
        "warnings": warnings,
    }


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Archive Douyin video metadata and transcripts.")
    parser.add_argument("--url", action="append", help="Douyin URL or pasted share text. Can be repeated.")
    parser.add_argument("--input", help="UTF-8 text file containing one or more Douyin links.")
    parser.add_argument("--output", required=True, help="Archive output directory.")
    parser.add_argument("--media", help="Existing local video/audio file to transcribe instead of downloading.")
    parser.add_argument("--fixture-transcript", help="Test/offline transcript text; skips live download and ASR.")
    parser.add_argument("--fixture-metadata", help="JSON file with extractor-like metadata for offline runs.")
    parser.add_argument("--notes", default="", help="Optional notes appended to transcript.md.")
    parser.add_argument("--download-backend", choices=["auto", "yt-dlp", "none"], default="auto")
    parser.add_argument("--asr-backend", choices=["auto", "faster-whisper", "none"], default="auto")
    parser.add_argument("--model-size", default=os.environ.get("FW_MODEL_SIZE", "small"))
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv or sys.argv[1:])
    urls = read_inputs(args)
    if not urls:
        print(json.dumps({"ok": False, "error": "No Douyin URL found in input."}, ensure_ascii=False), file=sys.stderr)
        return 2

    items = [process_url(url, args) for url in urls]
    print(json.dumps({"ok": True, "items": items}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
