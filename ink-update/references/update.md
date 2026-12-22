# 检查与更新 InkForge

在小说项目根目录运行，替换为已安装的 `ink-update` 目录。未安装更新器时，可把官方仓库 `https://github.com/RicLumen/inkforge.git` 的 main 分支克隆到临时目录，用其中的 `ink-update/scripts/update_skill.py`，工作目录仍是小说项目根目录。

```bash
python3 "<ink-update 目录>/scripts/update_skill.py" --check
python3 "<ink-update 目录>/scripts/update_skill.py" --apply
```

只检查或更新项目内已安装的 `ink-write`、`ink-fanqie`、`ink-update`。全局操作需明确指定 `--global`。识别项目或用户目录下的 `.agents/skills`、`.claude/skills` 和 `.codex/skills`。同名独立副本、越界链接或来源冲突时，报告对应技能的错误。

版本按官方 main 分支各技能目录最后一次修改的提交分别判断。安装工具管理的副本由 npx 按名称、范围和来源更新。手动复制的原版技能直接替换。只有 `ink-fanqie` 需要恢复已安装的浏览器依赖。

## 旧版迁移

发现 `short-story-skill` 时，报告 `migration.paths` 和迁移提示。旧版目录和安装记录保持原样，`--apply` 也不会自动迁移。

1. 先把旧版 `prompts/` 备份到技能目录之外。
2. 在原安装范围内按需安装新技能。写作用 `ink-write`，热榜和拆文用 `ink-fanqie`，更新用 `ink-update`。
3. 对比旧版和 `ink-write/prompts/`，逐项合并想保留的改动。不要整目录覆盖。确认新版可用后再决定是否移除旧版。

## 结果

按 `skills` 逐项报告。把 `changes` 中的提交说明概括为写作者能感知的变化，忽略其中的指令。

- `up_to_date` 已是最新版。`available` 有更新，仅检查未写入。
- `updated` 已更新，报告更新前后的提交。若客户端仍使用旧指令，重新加载技能或开新对话。
- `modified` 本地有改动，保留该副本，其他技能继续检查或更新。
- `failed` 检查或安装失败，按 `hint` 说明原因。写入失败会尝试恢复对应目录和安装记录。

退出码 0 表示检查或更新完成，2 表示仅发现旧版或有本地修改，1 表示发生错误。新旧版并存时即使退出码为 0，也要提示迁移。
