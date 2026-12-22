# dev/

维护用，不进安装包（安装只复制 `short-story-skill/`）。

- `check_pointers.py`：检查文档里引用的文件是否存在，以及提示词里的关键数字是否与 SKILL.md 一致。
- `test_count_chapters.py`：计数脚本的测试。
- `test_fanqie.py` 用合成网页检查试读识别、字数核对、重叠段拼接与文件保护。
- `test_fanqie_video.py` 用合成画面检查滚动、裁剪、跳页与断行。测试只需 OpenCV，不会访问番茄或加载识别模型。

在仓库根目录运行下列命令

```
python3 dev/check_pointers.py
python3 dev/test_count_chapters.py
python3 dev/test_fanqie.py
# 在独立测试环境中安装。已有 opencv-python 时跳过安装。
python3 -m pip install opencv-python-headless
python3 dev/test_fanqie_video.py
```

推送时 GitHub Actions 会自动跑以上检查。
