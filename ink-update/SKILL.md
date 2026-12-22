---
name: ink-update
description: 检查或升级 InkForge 已安装的 ink-write、ink-fanqie 和 ink-update，说明新版变化和旧版 short-story-skill 的迁移方法。仅用于技能本身的更新。
---

# 更新 InkForge

从小说项目根目录按[更新说明](references/update.md)运行 `scripts/update_skill.py`，脚本路径相对本技能目录。更新小说、状态卡或热榜时不走此流程。

- 询问是否有新版或新版改动时只检查。明确要求升级时加 `--apply`，明确要求全局操作时加 `--global`。
- 只处理指定范围内已安装的三个 InkForge 技能。逐项报告结果，遇到自定义文件时保留原件。
- 发现旧版时提示迁移。不得删除旧目录或覆盖其中的提示词，也不得用旧版提示词直接覆盖新版。
