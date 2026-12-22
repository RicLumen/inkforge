#!/usr/bin/env python3
"""Import one Fanqie chapter, optionally joining an overlapping local text or recording."""
import argparse
import json
import re
import sys
from difflib import SequenceMatcher
from html.parser import HTMLParser
from pathlib import Path
from http.client import HTTPException
from urllib.request import HTTPRedirectHandler, build_opener

# Visible glyphs of the reader's dc027189e0ba4cd typeface. U+E3E8 onwards,
# 20 positions per row. Unassigned slots are deliberately left unmapped.
GLYPHS = (
    "D在主特家军然表场4要只v和·6别还g现"
    "儿岁··此象月3出战工相o男直失世F都平"
    "文什VO将真T那当·会立些u是十张学气大"
    "爱两命全后东性通被1它乐接而感车山公了常"
    "以何可话先pi叫轻M士w着变尔快l个说少"
    "色里安花远7难师放t报认面道S·克地度I"
    "好机U民写把万同水新没书电吃像斯5为y白"
    "几日教看但第加候作上拉住有法r事应位利你"
    "声身国问马女他Y比父xAHNsX边美对所"
    "金活回意到z从j知又内因点Q三定8Rb正"
    "或夫向德听更·得告并本q过记L让打f人就"
    "者去原满体做经K走如孩cG给使物·最笑部"
    "·员等受k行一条果动光门头见往自解成处天"
    "能于名其发总母的死手入路进心来h时力多开"
    "已许d至由很界n小与Z想代么分生口再妈望"
    "次西风种带J·实情才这·E我神格长觉间年"
    "眼无不亲关结0友信下却重己老2音字m呢明"
    "之前高PB目太e9起稜她也W用方子英每理"
    "便四数期中C外样a海们任"
)
FONT = "DNMrHsV173Pd4pgy"
TRANSLATION = {0xE3E8 + i: c for i, c in enumerate(GLYPHS) if c != "·"}
UNKNOWN = re.compile(r"[\ue000-\uf8ff\ufffd\U000f0000-\U0010ffff]")
READER = re.compile(r"https://fanqienovel\.com/reader/([0-9]{1,20})/?(?:[?#].*)?")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def fetch(url):
    match = READER.fullmatch(url)
    if not match:
        raise ValueError("请提供番茄官网的 https://fanqienovel.com/reader/数字 章节链接。")
    item_id = match[1]
    with build_opener(NoRedirect).open(
        f"https://fanqienovel.com/reader/{item_id}", timeout=20
    ) as response:
        page = response.read(8 * 1024 * 1024).decode("utf-8")
    return parse_page(page, item_id)


class Paragraphs(HTMLParser):
    """Preserve the reader's paragraphs without executing remote markup."""

    def __init__(self):
        super().__init__()
        self.lines = []
        self.current = None
        self.gate = False

    def handle_starttag(self, tag, attrs):
        if dict(attrs).get("data-fanqie-type") == "pay_tag":
            self.gate = True
        if tag == "p":
            self.current = []
        elif tag == "br" and self.current is not None:
            self.current.append("\n")

    def handle_data(self, data):
        if self.current is not None and not self.gate:
            self.current.append(data)

    def handle_endtag(self, tag):
        if tag == "p" and self.current is not None:
            line = "".join(self.current).strip()
            if line:
                self.lines.append(line)
            self.current = None


def parse_page(page, item_id):
    marker = re.search(r"window\.__INITIAL_STATE__\s*=\s*", page)
    if not marker:
        raise ValueError("没有找到阅读页数据，请检查链接或页面验证。")
    try:
        state, _ = json.JSONDecoder().raw_decode(page, marker.end())
        chapter = state["reader"]["chapterData"]
        expected = int(chapter["chapterWordNumber"])
        body = chapter["content"]
        if str(chapter["itemId"]) != item_id or expected <= 0 or not isinstance(body, str):
            raise ValueError
    except (ValueError, TypeError, KeyError) as exc:
        raise ValueError("章节 ID、标注字数或正文无法核实，请检查阅读页。") from exc
    parsed = Paragraphs()
    parsed.feed(body)
    text = "\n".join(parsed.lines)
    if UNKNOWN.search(text):
        if f"font-family:{FONT}" in page and "dc027189e0ba4cd." in page:
            text = text.translate(TRANSLATION)
        if UNKNOWN.search(text):
            raise ValueError("遇到未识别的网页字体或字符，已停止导入。")
    if not text:
        raise ValueError("网页没有可读段落。")
    locked = parsed.gate or chapter.get("isChapterLock") or chapter.get("needPay") in (1, "1")
    return {
        "id": item_id, "title": chapter.get("title"), "expected": expected,
        "locked": bool(locked), "web_chars": len(text.replace("\n", "")),
    }, text


def index_text(text):
    positions = [i for i, c in enumerate(text) if c.isalnum()]
    return "".join(text[i] for i in positions), positions


def join_source(web, source, recording=False):
    """Find a unique shared passage close to the web cutoff, including across line wraps."""
    left, a = index_text(web)
    right, b = index_text(source)
    if len(left) < 20 or UNKNOWN.search(source):
        raise ValueError("试读内容过短或补充材料含乱码，无法安全拼接。")
    suffix = left[-240:]
    matches = SequenceMatcher(None, suffix, right, autojunk=False).get_matching_blocks()
    for i, j, size in reversed(matches):
        distance = len(suffix) - i - size
        if size < 20 or distance > (40 if recording else 0):
            continue
        shared = suffix[i:i + size]
        if right.find(shared) != right.rfind(shared) or left.find(shared) != left.rfind(shared):
            raise ValueError("衔接处有多处重复，无法确定拼接位置。")
        if j + size + distance >= len(b):
            break
        # Cut inside a matched passage so punctuation belongs to exactly one side.
        cut = size - 1
        return web[:a[len(left) - len(suffix) + i + cut]] + source[b[j + cut]:]
    raise ValueError("找不到可靠的衔接段，请从网页截断前一屏开始，保留至少一段重叠文字。")


def count_matches(text, expected):
    return expected in (len(text.replace("\n", "")), len("".join(text.split())))


def import_chapter(info, web, source=None, crop=None):
    expected = info["expected"]
    if not info["locked"] and count_matches(web, expected):
        return "complete", web
    if not source:
        return "preview" if info["locked"] else "unverified", web

    recording = source.suffix.lower() in {".mov", ".mp4"}
    if recording:
        from fanqie_video import read_video
        extra = read_video(source, crop)
    elif source.suffix.lower() == ".txt":
        extra = source.read_text(encoding="utf-8-sig").strip()
    else:
        raise ValueError("仅支持 UTF-8 TXT 或 MOV、MP4 竖屏录屏。")
    merged = join_source(web, extra, recording)
    status = "complete" if not recording and count_matches(merged, expected) else "review"
    return status, merged


def main():
    ap = argparse.ArgumentParser(description="导入番茄小说单章，检查试读截断，按重叠段拼接本地材料。")
    ap.add_argument("url", help="番茄 /reader/ 章节链接")
    ap.add_argument("--source", type=Path, help="包含截断前后内容的 TXT 或 MOV、MP4 录屏")
    ap.add_argument("--crop", nargs=2, type=int, metavar=("TOP", "BOTTOM"),
                    help="录屏顶部和底部裁掉的百分比，默认 10 6")
    ap.add_argument("-o", "--output", type=Path, help="指定正文文件名，待校对稿自动加 .review")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="只检查网页，不写文件")
    mode.add_argument("--preview", action="store_true", help="网页不完整时也单独保存试读稿")
    args = ap.parse_args()
    if args.check and (args.source or args.output):
        ap.error("--check 不能与 --source 或 -o 同用")
    if args.crop and (not args.source or args.source.suffix.lower() not in {".mov", ".mp4"}):
        ap.error("--crop 需要配合 --source 录屏使用")
    try:
        info, web = fetch(args.url)
        status, text = import_chapter(info, web, args.source, args.crop)
        info.update(status=status, chars=len(text.replace("\n", "")), paragraphs=len(text.splitlines()))
        partial = status in ("preview", "unverified")
        if partial:
            info["hint"] = "网页内容不完整。可用 --source 补充从截断前一屏开始的材料。"
            info["cutoff"] = web[-32:].replace("\n", "")
        if not args.check and (not partial or args.preview):
            dest = args.output or Path(f"fanqie-{info['id']}.txt")
            if partial:
                dest = dest.with_name(dest.stem + ".preview.txt")
            elif status == "review":
                dest = dest.with_name(dest.stem + ".review.txt")
                info["hint"] = "录屏识别或字数未能核对，请检查衔接、错字、漏段和结尾。"
            with dest.open("x", encoding="utf-8") as f:
                f.write(text + "\n")
            info["file"] = str(dest)
        print(json.dumps(info, ensure_ascii=False))
        return 0 if status == "complete" else 2
    except (OSError, ValueError, HTTPException) as exc:
        print(f"导入失败：{exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
