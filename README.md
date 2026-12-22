<div align="center">

<img src="assets/inkforge-title-light.svg#gh-light-mode-only" alt="InkForge" width="520" />
<img src="assets/inkforge-title-dark.svg#gh-dark-mode-only" alt="InkForge" width="520" />

### 中文短篇网文写作 skill

<img src="https://img.shields.io/badge/version-v2.0.0-555?style=flat-square" alt="版本" height="28" />
<img src="https://img.shields.io/badge/license-MITNC--1.0-555?style=flat-square" alt="License" height="28" />

</div>

<br />

## 安装

### 让 AI 帮你安装（推荐）

在支持安装 Skill 的 AI 工具里打开你写小说的文件夹，把下面这段话复制给 AI。

```text
请只在当前项目里安装这个仓库的写作技能 short-story-skill。
https://github.com/RicLumen/inkforge
请配好它需要的工具，确认能用后，告诉我怎么开始写第一篇故事。
```

<details>
<summary>手动安装（当前项目或全局）</summary>

两种方式任选一种。运行命令后，按提示选择你使用的 AI 工具。

**安装到当前项目（推荐）**

在小说项目的根目录打开终端，运行下面的命令。

```bash
npx skills add RicLumen/inkforge --skill short-story-skill
```

**全局安装**

如果希望在多个项目里使用同一个技能，可以选择全局安装。

```bash
npx skills add RicLumen/inkforge --skill short-story-skill -g
```

</details>

## 使用

装好后，在同一个项目里直接和 AI 聊。如果 AI 没有自动使用这个技能，可以在开头加一句“用 short-story-skill”。

### 用一句话开写

```text
帮我写一篇一万字左右的番茄悬疑短篇。婚礼当天，我收到了十年前失踪的姐姐发来的消息，她让我别回头。
```

故事会分批写。读完一批，随时可以告诉 AI 想改哪里。

```text
把姐姐发来的消息放到第一句，先别揭开她失踪的原因。
```

### 查每日热榜

```text
看看今天的番茄高热榜，列出标题、作者、分类和字数。
```

也可以看「渠道高热」或「全部」。首次查榜时，在弹出的电脑浏览器里登录番茄作家专区。看到感兴趣的作品，再按序号或标题点名。

```text
把第 3 篇的正文发给我。
```

### 拆解一篇短故事

把下面的链接换成你想看的番茄章节链接。

```text
帮我拆解这篇故事，看看开头怎么抓人、付费卡点留了什么悬念、结尾怎么回收伏笔。
https://fanqienovel.com/reader/7644837723752104510
```

如果番茄只展示试读，InkForge 会在电脑浏览器里查找并核对今日头条上的公开版本。无法确认全文时，AI 会说明读到了哪里，只分析已读部分。

## 更新

想知道有没有新版，可以直接问 AI。

```text
帮我检查 InkForge 有没有更新，告诉我新版改了什么。
```

想升级时，把下面这段话发给 AI。旧版没有更新入口时，也可以用这段话。

```text
请按这个仓库里的更新说明，把当前项目中的 InkForge 写作技能更新到最新版。
https://github.com/RicLumen/inkforge
如果我改过技能里的提示词，请保留我的修改。
```

默认只更新当前项目。全局安装的用户可以说“更新全局安装的 InkForge”。写作和查榜时不会自动升级。详见[更新说明](short-story-skill/references/update.md)。

## 故事是怎么写出来的

1. **你定题材和剧情方向**，AI 帮你梳理人物关系、时间线和未解的伏笔。
2. **分批写作**，第一批写引言和第 1–4 章，之后每批写 3–4 章，收尾时可以少写。字数和对话占比会自动统计。
3. **每批按八项标准评审**，逐条修改，通过后再往下写。改到第 3 轮仍有分歧时，AI 会给出两个版本，由你决定。
4. **写完后通读全篇**，检查人物、时间线和伏笔是否前后一致，再核对付费卡点的位置。

### 默认写作格式

| 项目 | 要求 |
| :-- | :-- |
| 总字数 | 动笔前不定，写到自然收束 |
| 引言 | 约 150 字 |
| 单章 | 500–1000 字，每章结尾留钩子 |
| 分段 | 短句为主，每段一到三句，不写大段，也不一句一段 |
| 截断点 | 锚点章（主角彻底决裂、亮出底牌或核心真相揭开的那一章）末尾就是付费卡点。全篇写完后，引言到锚点章应占全文 35%–55% |
| 对话占比 | 本批低于 15% 时，评审会点出来 |

[完整写作规则](short-story-skill/SKILL.md) · [每日热榜说明](short-story-skill/references/hotlist.md) · [番茄导入说明](short-story-skill/references/fanqie.md)

## 模型短测

六个模型写同两道 50–150 字小题的原样结果，见 [`samples/model-test.md`](samples/model-test.md)。

## 注意

AI 生成的内容发布前请人工审校，并按平台规则查原创性和敏感词。

## License

MITNC-1.0（`LicenseRef-MITNC-1.0`），见 [`LICENSE`](LICENSE)。
