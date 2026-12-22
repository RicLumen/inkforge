# 从电脑导入番茄单章

用户只需给出番茄小说的 `/reader/数字` 链接。只处理有权使用的单章。以下脚本路径相对本技能目录，执行时可改用绝对路径。正文文件保存在用户的工作区内，与创作稿分开。

## 按链接读取

```bash
python3 scripts/fanqie.py "https://fanqienovel.com/reader/7644837723752104510"
```

只核查来源和完整性时加 `--check`，不写正文文件。需要正文时直接导入，避免重复请求。

脚本先读取番茄阅读页，检查试读标记和字数。番茄正文不完整时，自动用临时浏览器会话访问今日头条同 ID 的公开文章，读取可见的标题与正文段落。不会复用个人登录状态。用户要求只访问番茄时加 `--fanqie-only`。

首次需要浏览器且提示缺少依赖时，在技能目录内执行以下命令，然后重跑原命令。使用 Node.js 20 或更新版本、npm 和本机已有的 Chrome 或 Edge。WSL 可通过 Windows 的 `node.exe` 调用 Windows 浏览器。

```bash
npm ci --ignore-scripts --prefix scripts/browser
```

浏览器脚本 `scripts/browser/toutiao.cjs` 只读取公开页面。若站点要求验证、页面缺失、来源不匹配或浏览器不可用，保留番茄的试读状态并说明原因。不要索要账号凭证或把同名文章直接当作全文。

## 核对结果

读取输出 JSON 的 `status`、`source`、`chars` 和 `expected`。采用今日头条版本时，`source_url` 给出实际来源。脚本要求文章地址与章节 ID 对应、标题一致、忽略空白后的全文以全部番茄试读文字开头，且提供了额外正文，总字数与番茄标注吻合。核对字数时兼容平台忽略空格的情况。

`locked`、`web_chars`、`web_paragraphs` 只描述番茄页面。最终状态以 `status` 为准。原站显示试读，同时 `source=toutiao` 且 `status=complete`，表示已从公开文章核对到全文。

| status | 结果与处理 |
| --- | --- |
| `complete` | 退出码 0。默认保存为 `fanqie-章节ID.txt`，可用 `-o` 指定文件。可继续分析全文。 |
| `preview` / `unverified` | 退出码 2。报告 `hint`，只分析已读部分。显式加 `--preview` 可以另存为 `*.preview.txt`。 |
| `review` | 退出码 2。本地 TXT 拼接后字数有差异，写入 `*.review.txt`，核对后再分析全文。 |

若用户已提供 UTF-8 TXT，可以加 `--source 参考稿.txt`，脚本将改用本地材料补充后文，不访问今日头条。TXT 需含试读结尾处可唯一定位的至少 20 个连续汉字或字母数字，匹配时忽略标点和换行。

以 `file` 字段为实际文件位置。脚本不会覆盖已有文件，退出码 1 表示导入失败。不要把导入稿放入技能包或提交到仓库。
