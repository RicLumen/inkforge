#!/usr/bin/env python3
"""List daily stories and retrieve selected articles on request."""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError

import fanqie

CHANNELS = ("全部", "番茄高热", "渠道高热")
BEIJING = timezone(timedelta(hours=8))


def board_rows(board):
    entries = board["entries"]
    if not entries or len(entries) != board["total"]:
        raise ValueError("榜单数量不符，未保存不完整的榜单。")
    rows = []
    for pos, item in enumerate(entries, 1):
        row = {key: item[key] for key in ("id", "title", "author", "channel", "expected", "intro", "tags")}
        if not isinstance(row["id"], str) or not re.fullmatch(r"[0-9]{0,20}", row["id"]):
            raise ValueError("榜单章节 ID 无效。")
        rows.append(dict(row, rank=pos, status="pending"))
    return rows


def resolve(row):
    """Some channel stories only have a public article and a dashboard excerpt."""
    item_id = row["id"]
    if not item_id or not row["title"] or not isinstance(row["expected"], int) or row["expected"] < 1:
        raise ValueError("榜单缺少可核对的链接、标题或字数。")
    try:
        info, prefix = fanqie.fetch(f"https://fanqienovel.com/reader/{item_id}")
    except HTTPError as exc:
        if exc.code not in (404, 410):
            raise
        prefix = row["intro"]
        if len("".join(prefix.split())) < 40 or fanqie.UNKNOWN.search(prefix):
            raise ValueError("阅读页不可用，榜单开头不足以核对。") from exc
        info = row
        row["checked_against"] = "榜单开头"
    else:
        if info["title"] != row["title"] or info["expected"] != row["expected"]:
            raise ValueError("番茄阅读页与榜单的标题或字数不一致。")
        row["checked_against"] = "番茄阅读页"
        if not info["locked"] and fanqie.count_matches(prefix, info["expected"]):
            return "fanqie", prefix
    article = fanqie.read_toutiao(item_id)
    # Some channel entries use a generic chapter label. Require the entire
    # dashboard excerpt and an exact character count in addition to the ID.
    if (info is row and isinstance(article, dict) and article.get("title") == "正文"
            and len(prefix) == 200):
        text = fanqie.verify_article(dict(info, title="正文"), prefix, article)
        row["checked_against"] = "榜单开头 200 字及总字数（头条标题为“正文”）"
        return "toutiao", text
    return "toutiao", fanqie.matching_article(info, prefix, article)


def write_file(dest, content):
    temp = dest.with_suffix(dest.suffix + f".{os.getpid()}.tmp")
    temp.write_text(content, encoding="utf-8")
    temp.replace(dest)


def save(folder, board):
    write_file(folder / "榜单.json", json.dumps(board, ensure_ascii=False, indent=2) + "\n")


def select_rows(board, channel, ranks=None, title=None):
    """Number rows in the displayed channel without changing the saved global order."""
    rows = [r for r in board["entries"] if channel == "全部" or r["channel"] == channel]
    numbered = list(enumerate(rows, 1))
    if ranks:
        if any(i < 1 or i > len(rows) for i in ranks):
            raise ValueError(f"{channel}共 {len(rows)} 篇，请按本次榜单序号选择。")
        return [numbered[i - 1] for i in dict.fromkeys(ranks)]
    if title is not None:
        query = title.strip()
        matches = [(i, r) for i, r in numbered if r["title"] == query]
        if not matches and query:
            matches = [(i, r) for i, r in numbered if query in r["title"]]
        if not matches:
            raise ValueError("当前榜单没有匹配的标题。")
        if len(matches) > 1:
            choices = "、".join(str(i) for i, _ in matches)
            raise ValueError(f"匹配到多篇作品，请按序号选择（{choices}）。")
        return matches
    return numbered


def result_entry(rank, row, folder, with_text):
    item = {"rank": rank, **{key: row[key] for key in ("title", "author", "channel", "tags", "expected")}}
    if with_text:
        for key in ("status", "source", "chars", "checked_against", "hint"):
            if key in row:
                item[key] = row[key]
        if row.get("file"):
            item["file"] = str((folder / row["file"]).resolve())
    return item


def filename(row):
    title = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "_", row["title"])[:55]
    return f"{row['id']}-{title}" + (".review.txt" if row["status"] == "review" else ".txt")


def cached(folder, row):
    if row.get("status") != "complete" or row.get("file") != filename(row):
        return False
    dest = folder / row["file"]
    return dest.is_file() and hashlib.sha256(dest.read_bytes()).hexdigest() == row.get("sha256")


def collect(folder, board, selected):
    for rank, row in selected:
        if cached(folder, row):
            continue
        for field in ("hint", "file", "source", "chars", "sha256", "checked_against"):
            row.pop(field, None)
        try:
            source, text = resolve(row)
            expected = row["expected"]
            matched = fanqie.count_matches(text, expected)
            row.update(source=source, status="complete" if matched else "review",
                       chars=fanqie.chapter_length(text, expected) if matched else len("".join(text.split()).replace("\u200c", "")))
            if not matched:
                row["hint"] = "开头匹配，字数有差异，请校对。"
            dest = folder / filename(row)
            content = (text + "\n").encode("utf-8")
            if dest.exists():
                if dest.read_bytes() != content:
                    raise ValueError("同名文件已存在且内容不同，已保留原文件。")
            else:
                with dest.open("xb") as f:
                    f.write(content)
            row.update(file=dest.name, sha256=hashlib.sha256(content).hexdigest())
        except (OSError, HTTPException, ValueError, subprocess.SubprocessError) as exc:
            row.update(status="failed", hint=str(exc)[:200])
        save(folder, board)
        print(f"第 {rank} 篇 {row['status']} {row.get('chars','-')}/{row['expected']} {row.get('hint','')}", file=sys.stderr, flush=True)


def daily(folder, day, *, refresh=False, remember=False):
    folder.mkdir(parents=True, exist_ok=True)
    cache = folder / "榜单.json"
    previous = {}
    if cache.is_file():
        board = json.loads(cache.read_text(encoding="utf-8"))
        if board["date"] != day:
            raise ValueError("榜单日期与目录不一致，请检查存放位置。")
        board_rows(board)
        if not refresh:
            return board
        previous = {row["id"]: row for row in board["entries"]}
    print("请在弹出的电脑浏览器中登录番茄作家专区，登录后自动读取热门故事。", file=sys.stderr, flush=True)
    args = ["--remember"] if remember else []
    raw = fanqie.run_browser("hotlist.cjs", *args, timeout=360)
    board = {"date": day, "total": raw["total"], "entries": board_rows(raw)}
    for row in board["entries"]:
        old = previous.get(row["id"])
        if (old and old.get("status") == "complete"
                and all(old[k] == row[k] for k in ("title", "author", "intro", "expected"))):
            for key in ("status", "file", "sha256", "source", "chars", "checked_against"):
                if key in old:
                    row[key] = old[key]
    save(folder, board)
    return board


def main():
    ap = argparse.ArgumentParser(description="默认只列出每日热榜，按序号或标题获取正文。")
    ap.add_argument("--output", type=Path, default=Path("每日热榜"), help="热榜存放目录")
    ap.add_argument("--channel", choices=CHANNELS, default="全部")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--list-only", action="store_true", help="只列榜单（默认）")
    mode.add_argument("--rank", type=int, nargs="+", help="按当前榜单的序号取正文，可指定多篇")
    mode.add_argument("--title", help="按完整标题或唯一匹配的标题片段取正文")
    mode.add_argument("--all", action="store_true", help="获取所选榜单的全部正文")
    ap.add_argument("--refresh", action="store_true", help="重新从作家专区取当天榜单")
    ap.add_argument("--remember", action="store_true", help="在本机独立浏览器目录保留作家专区登录状态")
    args = ap.parse_args()
    day = datetime.now(BEIJING).date().isoformat()
    folder = args.output / day
    try:
        board = daily(folder, day, refresh=args.refresh, remember=args.remember)
        selected = select_rows(board, args.channel, args.rank, args.title)
        with_text = args.all or args.rank is not None or args.title is not None
        if with_text:
            collect(folder, board, selected)
        entries = [result_entry(i, row, folder, with_text) for i, row in selected]
        result = {"date": day, "channel": args.channel, "total": len(entries), "entries": entries}
        print(json.dumps(result, ensure_ascii=False))
        return 0 if not with_text or all(item["status"] == "complete" for item in entries) else 2
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        print(f"热榜读取失败：{exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
