from pathlib import Path

from douyin_core import (
    extract_douyin_urls,
    make_video_key,
    normalize_metadata,
    render_markdown,
)


def test_extracts_douyin_urls_from_share_text():
    text = (
        "大学生实习经验 https://v.douyin.com/iABC123/ 复制打开抖音 "
        "https://www.douyin.com/video/7380000000000000000?previous_page=app_code_link"
    )

    assert extract_douyin_urls(text) == [
        "https://v.douyin.com/iABC123/",
        "https://www.douyin.com/video/7380000000000000000?previous_page=app_code_link",
    ]


def test_make_video_key_prefers_aweme_id_and_sanitizes_date_prefix():
    metadata = {"video_id": "7380000000000000000", "title": "大学生/简历:经验"}

    assert make_video_key(metadata, "https://www.douyin.com/video/7380000000000000000").endswith(
        "7380000000000000000"
    )
    assert "/" not in make_video_key(metadata, "https://www.douyin.com/video/738")
    assert ":" not in make_video_key(metadata, "https://www.douyin.com/video/738")


def test_normalize_metadata_accepts_yt_dlp_shape():
    raw = {
        "id": "738",
        "title": "实习简历怎么写",
        "uploader": "学姐",
        "webpage_url": "https://www.douyin.com/video/738",
        "like_count": 1200,
        "comment_count": 34,
        "repost_count": 12,
    }

    normalized = normalize_metadata(raw, "https://v.douyin.com/abc/")

    assert normalized["platform"] == "douyin"
    assert normalized["video_id"] == "738"
    assert normalized["title"] == "实习简历怎么写"
    assert normalized["author"] == "学姐"
    assert normalized["source_url"] == "https://v.douyin.com/abc/"
    assert normalized["resolved_url"] == "https://www.douyin.com/video/738"
    assert normalized["stats"]["like_count"] == 1200
    assert normalized["stats"]["comment_count"] == 34
    assert normalized["stats"]["share_count"] == 12


def test_render_markdown_contains_source_and_transcript():
    metadata = normalize_metadata(
        {"id": "738", "title": "实习经验", "uploader": "学长"},
        "https://www.douyin.com/video/738",
    )

    md = render_markdown(
        metadata=metadata,
        transcript_text="第一段文案",
        media_path=Path("media/source.mp4"),
        audio_path=Path("media/audio.wav"),
        asr_backend="fixture",
        notes="适合拆成三段选题。",
    )

    assert "# 实习经验" in md
    assert "Source URL: https://www.douyin.com/video/738" in md
    assert "Author: 学长" in md
    assert "第一段文案" in md
    assert "适合拆成三段选题。" in md
