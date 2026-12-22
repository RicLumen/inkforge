#!/usr/bin/env python3
"""Read the writer dashboard's daily short-story list, then check each article."""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from html import escape
from http.client import HTTPException
from pathlib import Path
from string import Template
from urllib.error import HTTPError
from urllib.parse import quote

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
    write_file(folder / "index.html", render(board))


def render(board):
    template = Template((Path(__file__).resolve().parents[1] / "assets/hotlist.html").read_text(encoding="utf-8"))
    labels = {"complete": "已核对", "review": "待校对", "failed": "未获取", "pending": "未读取"}
    rows = board["entries"]
    done = sum(row["status"] == "complete" for row in rows)
    summary = f"共 {len(rows)} 篇　·　已核对 {done} 篇　·　待处理 {len(rows) - done} 篇"
    buttons = "".join(f'<button data-filter="{name}">{name}</button>' for name in (*CHANNELS, "待处理"))
    blocks = []
    for row in rows:
        status, item_id = row["status"], row["id"]
        source = ""
        if item_id:
            url = (f"https://www.toutiao.com/article/{item_id}/" if row.get("source") == "toutiao"
                   else f"https://fanqienovel.com/reader/{item_id}")
            source = f'<a class="source" href="{url}" target="_blank" rel="noopener">来源 ↗</a>'
        local = ""
        if status in ("complete", "review") and row.get("file") == filename(row):
            local = f'<a class="read" href="{quote(row["file"])}" target="_blank" rel="noopener">读正文</a>'
        size = f'{row["expected"]:,} 字' if isinstance(row["expected"], int) else "字数未知"
        meta = " · ".join([row["author"], row["channel"], *row["tags"][:3], size])
        hint = row.get("hint", "")
        if status == "complete" and "200 字" in row.get("checked_against", ""):
            hint = row["checked_against"]
        if status == "review":
            hint = f'实读 {row["chars"]:,} 字，{hint}'
        blocks.append(
            f'<article data-channel="{escape(row["channel"])}" data-state="{status}">'
            f'<span class="num">{row["rank"]:02d}</span><div class="meta">'
            f'<h2>{escape(row["title"])}</h2><small>{escape(meta)}</small>'
            f'<p class="review">{escape(hint)}</p></div>'
            f'<aside><span class="status {status}">{labels[status]}</span>{source}{local}</aside></article>'
        )
    return template.substitute(day=escape(board["date"]), summary=summary, buttons=buttons, rows="".join(blocks))


def filename(row):
    title = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "_", row["title"])[:55]
    return f"{row['id']}-{title}" + (".review.txt" if row["status"] == "review" else ".txt")


def cached(folder, row):
    if row.get("status") != "complete" or row.get("file") != filename(row):
        return False
    dest = folder / row["file"]
    return dest.is_file() and hashlib.sha256(dest.read_bytes()).hexdigest() == row.get("sha256")


def collect(folder, board, channel="全部"):
    for row in board["entries"]:
        if channel != "全部" and row["channel"] != channel:
            continue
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
        print(f"{row['rank']}/{board['total']} {row['status']} {row.get('chars','-')}/{row['expected']} {row.get('hint','')}", file=sys.stderr, flush=True)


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
        if (old and cached(folder, old)
                and all(old[k] == row[k] for k in ("title", "author", "intro", "expected"))):
            for key in ("status", "file", "sha256", "source", "chars", "checked_against"):
                if key in old:
                    row[key] = old[key]
    save(folder, board)
    return board


def main():
    ap = argparse.ArgumentParser(description="按北京时间读取番茄作家专区每日热榜，默认导入整榜正文。")
    ap.add_argument("--output", type=Path, default=Path("每日热榜"), help="热榜存放目录")
    ap.add_argument("--channel", choices=CHANNELS, default="全部")
    ap.add_argument("--list-only", action="store_true", help="只列榜单，不导入正文")
    ap.add_argument("--refresh", action="store_true", help="重新从作家专区取当天榜单")
    ap.add_argument("--remember", action="store_true", help="在本机独立浏览器目录保留作家专区登录状态")
    args = ap.parse_args()
    day = datetime.now(BEIJING).date().isoformat()
    folder = args.output / day
    try:
        board = daily(folder, day, refresh=args.refresh, remember=args.remember)
        if not args.list_only:
            collect(folder, board, args.channel)
        save(folder, board)
        selected = [r for r in board["entries"] if args.channel == "全部" or r["channel"] == args.channel]
        result = {"date": day, "channel": args.channel, "total": len(selected), "folder": str(folder),
                  "complete": sum(r["status"] == "complete" for r in selected),
                  "index": str(folder / "index.html"),
                  "entries": [{k: v for k, v in row.items() if k not in ("intro", "sha256")} for row in selected]}
        print(json.dumps(result, ensure_ascii=False))
        return 0 if args.list_only or all(r["status"] == "complete" for r in selected) else 2
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        print(f"热榜读取失败：{exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
