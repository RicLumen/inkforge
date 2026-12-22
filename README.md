<div align="center">

<img src="assets/inkforge-title-light.svg#gh-light-mode-only" alt="InkForge" width="520" />
<img src="assets/inkforge-title-dark.svg#gh-dark-mode-only" alt="InkForge" width="520" />

</div>

InkForge 用来写中文短篇网文、查番茄热榜和拆解短故事，不适用于长篇、分卷大纲、世界观搭建、英文短篇或纯文学短篇。

## 环境依赖

- Python 3 用于计数、导入和更新，更新还需要 Git。
- Node.js ≥ 20 和 npm 用于 npx 安装/更新、查热榜和核对头条全文，后两项还需要 Chrome 或 Edge。

## 安装

### 让 AI 代装

```text
把 https://github.com/RicLumen/inkforge 的 skill 装到当前项目并配好依赖。
```

<details>
<summary>手动安装（当前项目 / 全局）</summary>

```bash
# 当前项目
npx skills add RicLumen/inkforge --skill ink-write ink-fanqie ink-update

# 全局
npx skills add RicLumen/inkforge --skill ink-write ink-fanqie ink-update -g
```

按需保留技能名。在装好的 `ink-fanqie/` 目录运行一次 `npm ci --ignore-scripts --prefix scripts/browser`，热榜和单章导入共用这套依赖。

</details>

## 3 个 skill 速查

用下表的命令调用，或直接说故事情节和需求。写作提示词可在 [ink-write/prompts/](ink-write/prompts/) 里改。

| 调用 | 用途 | 输出 / 结果 |
| --- | --- | --- |
| [`/ink-write`](ink-write/SKILL.md) | 构思、写作、评审、改稿<br>支持参考作品二次构思 | 构思在对话里<br>正文存入 `全文.md` |
| [`/ink-fanqie`](ink-fanqie/SKILL.md) | 查热榜、按序号或标题取文<br>导入番茄单章并拆解 | `每日热榜/YYYY-MM-DD/`<br>`fanqie-章节ID.md` |
| [`/ink-update`](ink-update/SKILL.md) | 检查或升级已安装的技能<br>默认只处理当前项目 | 对话报告版本和改动 |

- 查榜时在本机浏览器弹窗登录，支持「番茄高热 / 渠道高热 / 全部」；不索取账号、验证码或 Cookie，默认关窗后不保留会话。
- 单章链接用 `https://fanqienovel.com/reader/<章节ID>`。遇到试读会核对今日头条同 ID 的公开全文，也可配合本地全文 Markdown 拆解。
- 二次构思时给参考小说、链接、热榜序号或梗概，AI 会从性转、换身份、换背景、换题材中挑最能引出反转的改动，先给一案，你说开写再写正文。
- 更新按各技能目录的 Git 提交判断；有本地改动或新增文件的技能会保留原目录并跳过更新（不会自动合并），全局安装需明确指定。旧版 `short-story-skill` 见[迁移说明](ink-update/references/update.md#旧版迁移)。

## 写作规则

## 文件整理

每篇故事单独放在 `小说/日期-标题/`。正文使用 Markdown 文件 `全文.md`，可以用 VS Code、Typora、Obsidian 或其他编辑器打开。状态卡、参考稿和评审记录不会散在项目根目录。已有旧稿时，先让 AI 整理再继续写。

- 引言约 150 字，开头立住冲突。每章 500–1000 字，结尾留悬念。
- 首批写引言和第 1–4 章，之后每批 3–4 章，收尾可少写。每批评审后再继续。
- 付费卡点放在关键转折那一章的末尾，完稿后核对是否落在全文的 35%–55% 处。
- 没有子 agent 时，AI 在当前对话里复审，每批写完等你确认再继续。

## 模型手感参考

[六个模型的短测原稿](samples/model-test.md)，看各模型写网文冲突的手感，按口味挑。

## License

[MITNC-1.0](LICENSE) · 除 Anthropic 及协议列明的相关方外，可按协议自由使用、修改和商用。
