---
name: douyin-video-transcript
description: Use this whenever the user provides Douyin links or pasted Douyin share text and wants video copy, spoken transcript, subtitle-style text extraction, transcript archiving, or Markdown filing for Agent research workflows.
---

# Douyin Video Transcript Skill

Turn Douyin video links or local media files into transcript archives that Agents can reuse for research, copy analysis, and Markdown filing.

## What This Skill Does

Use the bundled CLI to process one or more Douyin URLs:

```bash
python scripts/douyin_transcript.py \
  --url "<douyin link or pasted share text>" \
  --output "<archive directory>"
```

It writes:

- `metadata.json`
- `transcript.json`
- `transcript.md`
- optional `media/source.*`
- optional `media/audio.wav`

## Default Workflow

1. Choose an output directory.
2. Run the CLI with the user's URL/share text.
3. Read the JSON result from stdout and open the generated `transcript.md`.
4. Report the archive path and summarize whether a transcript was produced.
5. If the user asks for filing or analysis, edit or create Markdown in the requested destination using the generated transcript as source material.

## Commands

### Single Link

```bash
python scripts/douyin_transcript.py \
  --url "https://v.douyin.com/xxxxx/" \
  --output "./archives"
```

### Batch File

```bash
python scripts/douyin_transcript.py \
  --input "./links.txt" \
  --output "./archives"
```

### Existing Local Media

```bash
python scripts/douyin_transcript.py \
  --url "https://www.douyin.com/video/7380000000000000000" \
  --media "./media/source.mp4" \
  --output "./archives"
```

### Offline Test / Manual Transcript

```bash
python scripts/douyin_transcript.py \
  --url "https://www.douyin.com/video/7380000000000000000" \
  --fixture-transcript "Known transcript text" \
  --output "./archives"
```

## Dependencies

The CLI is useful without optional dependencies because it can still parse links and write honest archive files. For full extraction:

| Tool | Use | Install |
| --- | --- | --- |
| `yt-dlp` | Download Douyin media when available | `python -m pip install -U yt-dlp` |
| `ffmpeg` or `imageio-ffmpeg` | Extract 16 kHz WAV audio from video | install system ffmpeg or `python -m pip install imageio-ffmpeg` |
| `faster-whisper` | Local speech-to-text | `python -m pip install faster-whisper` |

If dependencies are missing or platform access fails, the CLI records warnings in `transcript.json` and `transcript.md`. Do not claim transcript extraction succeeded unless the generated Markdown contains transcript text.

## Output Handling

After running the CLI:

1. Parse stdout JSON.
2. For each `items[]`, read `transcript_json` and `transcript_md`.
3. If `warnings` is non-empty, tell the user what dependency or platform issue blocked live extraction.
4. Preserve `source_url`, `resolved_url`, author/title fields, and original Markdown links in any downstream archive.

## OpenCLI Integration Pattern

When OpenCLI or another discovery tool returns candidate Douyin rows, save or pipe their URLs into a text file:

```bash
python scripts/douyin_transcript.py \
  --input "./candidate-links.txt" \
  --output "./archives"
```

The Skill consumes URLs; discovery tools should not need to know how ASR works.

## Safety Notes

- Do not bypass private, deleted, or login-only content.
- Avoid high-rate bulk processing; process a small batch first.
- Keep source URLs in every archive for attribution and manual verification.
- Platform behavior changes often; treat live extraction failures as normal operational states, not proof that a video has no speech.
