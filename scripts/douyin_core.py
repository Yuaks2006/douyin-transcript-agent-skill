from __future__ import annotations

import hashlib
import re
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlparse


DOUYIN_URL_RE = re.compile(
    r"https?://(?:v\.douyin\.com|www\.douyin\.com|m\.douyin\.com|iesdouyin\.com)/[^\s\"'<>，。；、]+",
    re.IGNORECASE,
)
VIDEO_ID_RE = re.compile(r"(?:/share)?/video/(\d+)")
WINDOWS_FORBIDDEN_RE = re.compile(r'[<>:"/\\|?*\x00-\x1f]+')


def extract_douyin_urls(text: str) -> list[str]:
    """Return Douyin URLs from pasted share text while preserving order."""
    if not text:
        return []
    urls: list[str] = []
    seen: set[str] = set()
    for match in DOUYIN_URL_RE.finditer(text):
        url = match.group(0).rstrip(").,，。；;!")
        if url not in seen:
            urls.append(url)
            seen.add(url)
    return urls


def extract_video_id(value: str) -> str:
    parsed = urlparse(value)
    match = VIDEO_ID_RE.search(parsed.path)
    if match:
        return match.group(1)
    query = parsed.query
    for key in ("modal_id=", "aweme_id=", "item_id="):
        if key in query:
            tail = query.split(key, 1)[1]
            return re.split(r"[&#]", tail, maxsplit=1)[0]
    if value.isdigit():
        return value
    return ""


def slugify(value: str, *, max_length: int = 48) -> str:
    value = WINDOWS_FORBIDDEN_RE.sub("-", value or "").strip(" .-_")
    value = re.sub(r"\s+", "-", value)
    value = re.sub(r"-{2,}", "-", value)
    if not value:
        return "untitled"
    return value[:max_length].strip(" .-_") or "untitled"


def make_video_key(metadata: dict[str, Any], source_url: str) -> str:
    video_id = str(metadata.get("video_id") or metadata.get("id") or extract_video_id(source_url) or "")
    if not video_id:
        video_id = hashlib.sha1(source_url.encode("utf-8")).hexdigest()[:12]
    date_prefix = datetime.now().strftime("%Y%m%d")
    title = slugify(str(metadata.get("title") or metadata.get("desc") or "douyin-video"), max_length=36)
    return f"{date_prefix}-{title}-{video_id}"


def normalize_metadata(raw: dict[str, Any] | None, source_url: str) -> dict[str, Any]:
    raw = raw or {}
    video_id = str(
        raw.get("id")
        or raw.get("video_id")
        or raw.get("aweme_id")
        or extract_video_id(str(raw.get("webpage_url") or source_url))
        or ""
    )
    title = str(raw.get("title") or raw.get("desc") or raw.get("description") or "Untitled Douyin Video")
    author = str(
        raw.get("uploader")
        or raw.get("creator")
        or raw.get("author")
        or (raw.get("owner") or {}).get("nickname", "")
        or ""
    )
    resolved_url = str(raw.get("webpage_url") or raw.get("resolved_url") or "")
    if not resolved_url and video_id:
        resolved_url = f"https://www.douyin.com/video/{video_id}"

    return {
        "platform": "douyin",
        "source_url": source_url,
        "resolved_url": resolved_url or source_url,
        "video_id": video_id,
        "title": title,
        "author": author,
        "published_at": raw.get("timestamp") or raw.get("upload_date") or raw.get("published_at") or "",
        "duration": raw.get("duration") or "",
        "stats": {
            "like_count": raw.get("like_count") or raw.get("digg_count") or "",
            "comment_count": raw.get("comment_count") or "",
            "share_count": raw.get("repost_count") or raw.get("share_count") or "",
            "collect_count": raw.get("collect_count") or "",
        },
        "raw": raw,
    }


def render_markdown(
    *,
    metadata: dict[str, Any],
    transcript_text: str,
    media_path: Path | None,
    audio_path: Path | None,
    asr_backend: str,
    notes: str = "",
) -> str:
    stats = metadata.get("stats") or {}
    lines = [
        f"# {metadata.get('title') or 'Untitled Douyin Video'}",
        "",
        f"- Platform: {metadata.get('platform', 'douyin')}",
        f"- Source URL: {metadata.get('source_url', '')}",
        f"- Resolved URL: {metadata.get('resolved_url', '')}",
        f"- Video ID: {metadata.get('video_id', '')}",
        f"- Author: {metadata.get('author', '')}",
        f"- Published At: {metadata.get('published_at', '')}",
        (
            "- Stats: "
            f"likes={stats.get('like_count', '')}, "
            f"comments={stats.get('comment_count', '')}, "
            f"shares={stats.get('share_count', '')}, "
            f"collects={stats.get('collect_count', '')}"
        ),
        f"- Media File: {media_path.as_posix() if media_path else ''}",
        f"- Audio File: {audio_path.as_posix() if audio_path else ''}",
        f"- ASR Backend: {asr_backend}",
        "",
        "## Transcript",
        "",
        transcript_text.strip() or "_No transcript text was produced._",
    ]
    if notes:
        lines.extend(["", "## Notes", "", notes.strip()])
    lines.append("")
    return "\n".join(lines)
