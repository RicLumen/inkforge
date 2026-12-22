# InkForge 开发检查

三个技能独立安装。写作和计数在 `ink-write/`，热榜、单章导入与浏览器在 `ink-fanqie/`，统一更新在 `ink-update/`。

在仓库根目录运行。浏览器测试使用本机 Chrome 或 Edge，WSL 调用 Windows 浏览器时把最后一行的 `node` 换成 `node.exe`。

```bash
python3 dev/check_pointers.py
python3 -m unittest discover -s dev -p 'test_*.py'
npm ci --ignore-scripts --prefix ink-fanqie/scripts/browser
node --test --test-concurrency=1 dev/test_toutiao.cjs dev/test_hotlist.cjs
```

- `check_pointers.py` 核对首页链接、技能名、技能内文件引用和写作规则中的数字。
- `test_count_chapters.py` 检查字数、对话占比和付费卡点。
- `test_fanqie.py` 和 `test_toutiao.cjs` 检查正文匹配、试读识别和文件保护。
- `test_hotlist.py` 和 `test_hotlist.cjs` 检查榜单加载、去重、按需取文和缓存。
- `test_update_skill.py` 在临时 Git 仓库中检查部分安装、分技能版本、旧版迁移提示、修改保护和失败恢复。

测试使用合成页面和临时文件，不需要登录。推送和提交 PR 时 GitHub Actions 自动运行这些检查。
