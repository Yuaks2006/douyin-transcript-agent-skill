import json
import subprocess
import sys
import types
from pathlib import Path

import douyin_transcript


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "douyin_transcript.py"


def test_cli_fixture_mode_writes_archive_files(tmp_path):
    result = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            "--url",
            "https://www.douyin.com/video/7380000000000000000",
            "--output",
            str(tmp_path),
            "--fixture-transcript",
            "这是一段测试文案",
            "--notes",
            "适合做简历选题。",
        ],
        text=True,
        capture_output=True,
    )

    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    archive_dir = Path(payload["items"][0]["archive_dir"])
    assert (archive_dir / "metadata.json").exists()
    assert (archive_dir / "transcript.json").exists()
    assert (archive_dir / "transcript.md").exists()
    md = (archive_dir / "transcript.md").read_text(encoding="utf-8")
    assert "这是一段测试文案" in md
    assert "https://www.douyin.com/video/7380000000000000000" in md
    assert "适合做简历选题。" in md


def test_find_ffmpeg_uses_imageio_fallback(monkeypatch):
    fake_module = types.SimpleNamespace(get_ffmpeg_exe=lambda: "C:/fake/ffmpeg.exe")
    monkeypatch.setattr(douyin_transcript.shutil, "which", lambda name: None)
    monkeypatch.setitem(sys.modules, "imageio_ffmpeg", fake_module)

    assert douyin_transcript.find_ffmpeg() == "C:/fake/ffmpeg.exe"


def test_build_ytdlp_command_falls_back_to_python_module(monkeypatch):
    monkeypatch.setattr(douyin_transcript.shutil, "which", lambda name: None)

    assert douyin_transcript.build_ytdlp_command("--version") == [
        sys.executable,
        "-m",
        "yt_dlp",
        "--version",
    ]
