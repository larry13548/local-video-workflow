# ![Local Video Workflow · 本地视频制作工作流](assets/cover.png)

## 01　Skill 简介

**Local Video Workflow** 是一套给视频创作者和 AI 助手共用的剪辑工作流。适合有旁白的纪录短片、年度回顾和知识视频。

从分镜到交付，你可以让 Agent 按同一份[制作流程](SKILL.md)协作，也可以只用其中一个工具。两个工具都在本地运行，无需剪辑软件会员或付费 API。

## 02　核心问题

- **改了一句旁白，哪些镜头要跟着看？** 一句话可能从站台说到车窗，只看字幕起点会漏掉后一镜。
- **删掉一段，后面还对得上吗？** 画面缩短了，字幕、音乐落点和章节标记可能还停在原来的位置。
- **导出后，哪里值得再看一遍？** 逐段找黑场和意外定格很费时间，整片响度和峰值也需要实测。

## 03　解决方案

| 制作环节 | 具体做法 | 拿到的结果 |
| :--- | :--- | :--- |
| 定位改动 | [字幕对照工具](scripts/map_cuts.py) 把每条字幕的完整时段与镜头表逐一对照 | 标有镜号和句内切点的 CSV |
| 局部重剪 | 按[修改与验收指南](references/revision.md)检查前后句、叠化、声音和下游时码 | 一份可逐项复看的修改清单 |
| 成片检查 | [视频检查工具](scripts/check_video.py) 解码成片，找出黑场与静止区间，测量综合响度和真峰值 | 带时间码和测量值的 JSON 报告 |

### 看一个 8 秒的例子

![站台镜头在第 2 秒切到车窗，第一句字幕持续到第 2.5 秒。](assets/timeline.png)

「火车开了，我才想起来。」在 **第 60 帧** 跨过一个切点。改这句时，要连看 **V01 和 V02**，听尾音落在哪里，再决定是否移动剪点。

<p align="center">
  <a href="https://github.com/larry13548/local-video-workflow/archive/refs/heads/main.zip"><strong>下载完整 Skill</strong></a>　·　
  <a href="SKILL.md">阅读八步工作流</a>　·　
  <a href="https://github.com/larry13548/local-video-workflow/releases">版本记录</a>
</p>

## 选择使用方式

### 使用能加载 Skill 的 Agent

本项目遵循 [Agent Skills 规范](https://agentskills.io/specification)。下载后将解压目录由 `local-video-workflow-main` 更名为 `local-video-workflow`，保留整个目录。按所用工具选择下表中的项目路径，确认 `SKILL.md` 直接位于该目录下。

| Agent | 放在项目根目录下的位置 |
| :--- | :--- |
| [Claude Code](https://code.claude.com/docs/en/skills) | `.claude/skills/local-video-workflow/` |
| [Gemini CLI](https://geminicli.com/docs/cli/skills/) | `.gemini/skills/local-video-workflow/` |
| [GitHub Copilot · VS Code](https://code.visualstudio.com/docs/agents/reference/agent-skills-reference) | `.github/skills/local-video-workflow/` |
| [Cursor](https://cursor.com/docs/context/skills) | `.cursor/skills/local-video-workflow/` |
| [Antigravity](https://antigravity.google/docs/skills/) · [Codex](https://developers.openai.com/codex/skills/) | `.agents/skills/local-video-workflow/` |

在项目中新开会话，将下面这段交给 Agent。运行脚本需要本地文件和终端权限。若 Gemini CLI 跳过未受信任的项目，可将完整目录放到个人路径 `~/.gemini/skills/local-video-workflow/`。

> 用 local-video-workflow 检查我的镜头表、SRT 和成片。先列出一句话跨镜头的位置，再检查黑场、静帧和响度。按时间码给我复看清单，保留原片。

### 使用普通聊天模型

在 ChatGPT、Claude、Gemini、DeepSeek 等对话中，附上或粘贴[工作流](SKILL.md)及需要检查的文字资料。下面这段也可以单独使用。

```text
请做我的剪辑助理。我会提供项目帧率、字幕和镜头表。
按每条字幕的起止时间列出它覆盖的全部镜头，并标出句内切点。
如果我删去一段，请列出受影响的字幕、转场、音效和章节。
按「时间码｜镜号｜改动影响｜建议复看」输出。
如果我提供了检测报告，把黑场与静止区间加入复看清单。
只依据收到的材料判断。未看到的画面、未听到的声音请标为待核实。
```

聊天模型可以协助分析资料。需要准确帧号或音频测量值时，请运行下方工具，再把结果交给模型。分享前可先去掉项目中的敏感内容。

### 只用本地命令行

在下载的 Skill 目录中运行。字幕对照只需 Python 3.9 或更高版本。示例包含[镜头表](assets/shots.csv)和 [SRT 字幕](assets/voice.srt)，无需下载视频。

```sh
python3 scripts/map_cuts.py assets/shots.csv assets/voice.srt --fps 30
```

检查自己的成片还需要 FFmpeg 和 ffprobe。将文件名替换为实际路径。

```sh
python3 scripts/check_video.py "成片.mp4"
```

<details>
<summary><strong>输入格式、检测范围与使用限制</strong></summary>

- 镜头表使用连续的单层主画面，必需列为「镜号」「入点」「出点（不含）」。从第 0 帧开始，出点归入下一镜。帧率按实际项目填写。
- 字幕时段用于定位，不能替代对真实尾音、表情和动作的判断。具体剪辑仍需结合工程执行。
- 视频工具检查首条非封面视频轨和首条音轨。黑场、静止提示可能来自有意留白或资料照片。综合响度与真峰值是整轨指标。
- 上表链接指向各工具的接入文档。不同版本的加载方式和权限可能有差异。模型服务是否收费取决于所用平台。

</details>
