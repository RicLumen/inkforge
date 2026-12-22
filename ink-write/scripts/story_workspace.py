#!/usr/bin/env python3
"""Create an isolated InkForge workspace for one story."""
from __future__ import annotations

import argparse
import re
import shutil
from datetime import date
from pathlib import Path

DEFAULT_ROOT = "小说"
SCRIPT_DIR = Path(__file__).resolve().parent
TEMPLATE = SCRIPT_DIR.parent / "references" / "state-card.md"


def safe_title(title: str) -> str:
    value = re.sub(r"[\\/:*?\"<>|\x00-\x1f]", " ", title).strip()
    value = re.sub(r"\s+", "-", value)
    return (value[:48] or "未命名故事").strip("-") or "未命名故事"


def create_workspace(title: str, root: Path = Path(DEFAULT_ROOT)) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    prefix = f"{date.today().isoformat()}-{safe_title(title)}"
    folder = root / prefix
    index = 2
    while folder.exists():
        folder = root / f"{prefix}-{index}"
        index += 1
    folder.mkdir()
    (folder / "参考").mkdir()
    (folder / "评审").mkdir()
    (folder / "全文.md").write_text("", encoding="utf-8")
    shutil.copyfile(TEMPLATE, folder / "状态卡.md")
    return folder


def migrate_root(root: Path = Path("."), destination_root: Path = Path(DEFAULT_ROOT)) -> Path:
    found = [root / name for name in ("全文.md", "全文.txt", "状态卡.md") if (root / name).is_file()]
    if not found:
        raise FileNotFoundError("当前目录没有找到全文.md、全文.txt 或 状态卡.md。")
    destination_root.mkdir(parents=True, exist_ok=True)
    folder = destination_root / f"{date.today().isoformat()}-待整理"
    index = 2
    while folder.exists():
        folder = destination_root / f"{date.today().isoformat()}-待整理-{index}"
        index += 1
    folder.mkdir()
    (folder / "参考").mkdir()
    (folder / "评审").mkdir()
    for source in found:
        target = folder / ("全文.md" if source.name == "全文.txt" else source.name)
        shutil.move(str(source), str(target))
    if not (folder / "状态卡.md").exists():
        shutil.copyfile(TEMPLATE, folder / "状态卡.md")
    return folder


def main() -> int:
    parser = argparse.ArgumentParser(description="创建或整理 InkForge 的单篇小说工作区。")
    sub = parser.add_subparsers(dest="command", required=True)
    init = sub.add_parser("init", help="创建一篇新故事的独立目录")
    init.add_argument("title")
    init.add_argument("--root", type=Path, default=Path(DEFAULT_ROOT))
    migrate = sub.add_parser("migrate-root", help="把根目录散落的旧稿移入独立目录")
    migrate.add_argument("--root", type=Path, default=Path("."))
    migrate.add_argument("--destination", type=Path, default=Path(DEFAULT_ROOT))
    args = parser.parse_args()
    folder = create_workspace(args.title, args.root) if args.command == "init" else migrate_root(args.root, args.destination)
    print(folder)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
