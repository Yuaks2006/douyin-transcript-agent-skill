# Douyin Transcript Agent Skill

> 把抖音链接或本地视频转成可归档、可检索、可交给 Agent 分析的 Markdown 文案素材。

[![Agent Skill](https://img.shields.io/badge/Agent-Skill-111827)](#作为-agent-skill-使用)
[![ASR](https://img.shields.io/badge/ASR-faster--whisper-2563eb)](https://github.com/SYSTRAN/faster-whisper)
[![License](https://img.shields.io/badge/license-MIT-16a34a)](LICENSE)

`douyin-transcript-agent-skill` 是一个面向 Agent 工作流的抖音视频文案提取 Skill。它把“视频链接/本地视频”整理成稳定的本地归档结构：

```text
metadata.json
transcript.json
transcript.md
media/source.mp4
media/audio.wav
```

适合用于自媒体选题研究、同行内容分析、简历/实习/求职类视频口播稿整理，以及后续的 Markdown 素材库建设。

## 它解决什么问题

手工流程通常是：

```text
找到视频 -> 复制链接 -> 下载/提取音频 -> 转写文案 -> 整理来源 -> 归档 Markdown
```

这个 Skill 把中间几步封装成一个可被 Agent 调用的命令：

```bash
python scripts/douyin_transcript.py \
  --url "https://www.douyin.com/video/7380000000000000000" \
  --output ./archives
```

## 特性

- 从抖音分享文本中提取 URL
- 解析短链跳转，保留原始链接和解析后链接
- 支持 `yt-dlp` 下载媒体，失败时写入明确 warning
- 支持本地视频/音频作为输入
- 使用 `ffmpeg` 或 `imageio-ffmpeg` 提取 16 kHz 单声道音频
- 使用 `faster-whisper` 本地转写中文口播
- 输出 `metadata.json`、`transcript.json`、`transcript.md`
- 支持 fixture 模式，方便测试和离线演示

## 安装

建议使用虚拟环境：

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -U pip
python -m pip install -r requirements.txt
```

Windows PowerShell：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -U pip
python -m pip install -r requirements.txt
```

如果系统没有 `ffmpeg`，本项目会尝试使用 `imageio-ffmpeg`。你也可以自行安装系统 ffmpeg。

## 快速开始

### 只给链接

```bash
python scripts/douyin_transcript.py \
  --url "https://v.douyin.com/example/" \
  --output ./archives
```

### 批量链接

```bash
python scripts/douyin_transcript.py \
  --input ./examples/links.txt \
  --output ./archives
```

### 已有本地视频

```bash
python scripts/douyin_transcript.py \
  --url "https://www.douyin.com/video/7380000000000000000" \
  --media ./media/source.mp4 \
  --output ./archives
```

### 离线测试

```bash
python scripts/douyin_transcript.py \
  --url "https://www.douyin.com/video/7380000000000000000" \
  --fixture-transcript "这是一段测试文案" \
  --output ./archives
```

## 输出结构

```text
archives/
  douyin/
    20260701-Untitled-Douyin-Video-7380000000000000000/
      metadata.json
      transcript.json
      transcript.md
      media/
        source.mp4
        audio.wav
```

`transcript.md` 会包含：

- 原始链接
- 解析后链接
- 视频 ID
- 作者与标题
- 互动数据
- 媒体文件路径
- ASR 后端
- 文案正文
- warning 或人工备注

## 作为 Agent Skill 使用

把本仓库放入你的 Agent skills 目录，并在任务中让 Agent 读取 `SKILL.md`。

推荐调用方式：

```bash
python scripts/douyin_transcript.py \
  --url "<douyin link or share text>" \
  --output "<archive directory>"
```

Agent 后续可以读取生成的 `transcript.md`，按你的要求归档到知识库、选题库或项目 Markdown 文件中。

## 能力边界

现实一点说，它不是“万能抖音爬虫”。

- 抖音链接直下依赖 `yt-dlp` 和平台接口状态，可能被 cookie、登录态或风控拦住
- 私密、删除、不可访问或强登录内容不会被绕过
- ASR 质量取决于音频质量、口音、背景音和模型大小
- 默认模型是 `small`，更快可用 `tiny`，更准可用更大的 faster-whisper 模型
- 批量处理请控制频率，先小批量验证

## 和 OpenCLI 串联

推荐组合：

1. 用 `douyin-pulse-opencli` 搜索候选视频
2. 把结果中的 `url` 保存成文本或 JSON
3. 用本 Skill 批量生成文案归档
4. 让 Agent 分析脚本结构、选题角度、标题钩子和评论区线索

## 测试

```bash
PYTHONPATH=./scripts pytest -q
```

Windows PowerShell：

```powershell
$env:PYTHONPATH = ".\scripts"
pytest -q
```

## 合规提醒

请只处理你有权访问的公开视频或本地媒体。不要用本项目绕过平台限制、搬运他人内容、批量骚扰接口或侵犯创作者权益。归档和分析时请保留来源链接，并遵守平台规则与当地法律。

## License

MIT
