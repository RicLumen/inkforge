# dev/

维护用，不进安装包（安装只复制 `short-story-skill/`）。

- `check_pointers.py`：检查文档里引用的文件是否存在，以及提示词里的关键数字是否与 SKILL.md 一致。
- `test_count_chapters.py`：计数脚本的测试。
- `test_update_skill.py` 使用临时 Git 仓库验证检查更新、项目和全局隔离、用户修改保护及失败恢复，不改动真实安装。
- `test_fanqie.py` 用合成网页检查完整性、跨站匹配、TXT 拼接和输出保护。
- `test_toutiao.cjs` 在本机浏览器中模拟动态文章页面，检查延迟加载和隐藏段落。测试不向小说站点发请求。
- `test_hotlist.py` 和 `test_hotlist.cjs` 检查全榜加载、去重、默认只列榜、按序号或标题取文、来源核对与断点续跑。使用模拟数据，无需真实登录。

在仓库根目录运行下列命令。浏览器测试需要 Node.js 20 以上和 Chrome 或 Edge。WSL 使用 Windows 浏览器时，最后一行使用 `node.exe`。

```bash
python3 dev/check_pointers.py
python3 dev/test_count_chapters.py
python3 dev/test_update_skill.py
python3 dev/test_fanqie.py
python3 dev/test_hotlist.py
npm ci --ignore-scripts --prefix short-story-skill/scripts/browser
node --test dev/test_toutiao.cjs dev/test_hotlist.cjs
```

推送时 GitHub Actions 会自动跑以上检查。
