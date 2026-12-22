<div align="center">

<img src="assets/inkforge-title-light.svg#gh-light-mode-only" alt="InkForge" width="520" />
<img src="assets/inkforge-title-dark.svg#gh-dark-mode-only" alt="InkForge" width="520" />

### 中文短篇网文写作 skill

<img src="https://img.shields.io/badge/version-v2.0.0-555?style=flat-square" alt="版本" height="28" />
<img src="https://img.shields.io/badge/license-MIT-555?style=flat-square" alt="License" height="28" />

</div>

<br />

## 怎么写

构思、写作、评审三个角色分批循环：

1. 构思角色给下一批的方向，并维护一张状态卡（主线、锚点、基调、视角、时间线、人物画像、人物状态、未收伏笔）。
2. 写作角色按方向写一批，第一批是引言加第 1–4 章，之后每批 3–4 章（收尾批可更少），写完用计数脚本统计已写全文的字数和对话占比。
3. 评审角色按八项量表逐项评，写作角色逐条改，评审给出“不用再改”才进下一批；同一批改到第 3 轮仍有分歧，交给用户定。
4. 全篇写完后，评审角色对照全文核对状态卡，查前后是否自洽，再用脚本核对截断点。

评审最好在独立子 agent 或独立会话里运行，只看本批正文、状态卡、脚本输出和量表。

## 格式要点

| 项目 | 要求 |
| :-- | :-- |
| 总字数 | 动笔前不定，写到自然收束 |
| 引言 | 约 150 字 |
| 单章 | 500–1000 字，每章结尾留钩子 |
| 分段 | 短句为主，每段一到三句，不写大段，也不一句一段 |
| 截断点 | 锚点章（主角彻底决裂、亮出底牌或核心真相揭开的那一章）末尾就是付费卡点；全篇写完后，引言到锚点章应占全文 35%–55% |
| 对&#8288;话&#8288;占&#8288;比 | 本批低于 15% 时，评审会点出来 |

完整规则见 [`short-story-skill/SKILL.md`](short-story-skill/SKILL.md)。

## 安装

```bash
npx skills add RicLumen/inkforge --skill short-story-skill
```

## 使用

装好后用命令开写，后面直接说你想写什么：

```text
/short-story-skill 你想写什么
```

计数脚本也可以单独运行：

```bash
python3 short-story-skill/scripts/count_chapters.py 全文.txt --batch-from 5
python3 short-story-skill/scripts/count_chapters.py 全文.txt --anchor-chapter 6 --final
```

### 每日热榜

```text
/short-story-skill 每日热榜，获取今天全部热门故事的正文
/short-story-skill 只看今天的渠道高热榜单
```

Skill 会打开番茄作家专区的「热门故事」。在电脑浏览器里登录后，按页面实际条数读取全部作品，逐篇核对正文。阅读页可按番茄高热、渠道高热和待处理状态筛选，也能搜索书名、作者和题材。

使用下方同一套浏览器依赖。安装后也能直接在仓库根目录运行。

```bash
python3 short-story-skill/scripts/hotlist.py
```

打开 `每日热榜/YYYY-MM-DD/index.html` 阅读。日期按北京时间计算，当天再次运行会复用已核对的文件。需要重新取榜时加 `--refresh`。登录状态、筛选命令和文件说明见[每日热榜说明](short-story-skill/references/hotlist.md)。

### 从番茄链接导入短故事

在电脑上给 Skill 一个番茄章节链接即可。

```text
/short-story-skill 帮我拆解这篇短故事的开头、卡点和结局 https://fanqienovel.com/reader/7644837723752104510
```

如果番茄只展示试读，Skill 会在本机浏览器里打开今日头条同 ID 的公开文章。只有地址、标题、全部试读内容和标注字数都能核对上，才会采用该版本。部分作品没有对应的公开全文，此时只报告能读到的范围。

脚本也可单独使用。首次使用浏览器功能时需要 Node.js 20 以上、npm 和电脑上的 Chrome 或 Edge。在仓库根目录运行下列命令。

```bash
npm ci --ignore-scripts --prefix short-story-skill/scripts/browser
python3 short-story-skill/scripts/fanqie.py "https://fanqienovel.com/reader/7644837723752104510" --check
```

去掉 `--check` 即可将核对过的正文保存到当前目录。加 `--fanqie-only` 则只访问番茄，无需浏览器依赖。详见[番茄导入说明](short-story-skill/references/fanqie.md)。

## 目录

```
inkforge/
├── .github/workflows/check.yml   # 推送时跑 dev/ 里的检查
├── dev/                          # 维护用，不进安装包
│   ├── check_pointers.py         # 文档引用和关键数字检查
│   ├── test_count_chapters.py    # 计数脚本测试
│   ├── test_fanqie.py            # 网页识别和完整性测试
│   ├── test_toutiao.cjs          # 浏览器读取测试
│   └── test_hotlist.*            # 每日热榜测试
├── samples/model-test.md         # 模型短测结果
└── short-story-skill/            # 安装包
    ├── SKILL.md                  # 流程和全部规则
    ├── assets/hotlist.html       # 本地阅读页模板
    ├── prompts/                  # 构思 / 写作 / 评审提示词
    ├── references/               # 评审量表、状态卡、去 AI 味检查、番茄导入
    └── scripts/                  # 计数、章节导入、每日热榜和浏览器读取
```

## 模型短测

六个模型写同两道 50–150 字小题的原样结果，见 [`samples/model-test.md`](samples/model-test.md)。

## 注意

AI 生成的内容发布前请人工审校，并按平台规则查原创性和敏感词。

## License

MIT，见 [`LICENSE`](LICENSE)。
