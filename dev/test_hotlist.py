"""Offline tests for the daily board and per-story checks."""
import io
import json
import sys
from contextlib import redirect_stdout
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "short-story-skill/scripts"))
import hotlist as hl

DAY = "2026-12-22"
PREFIX = "窗外下了一场雨。" * 25
BODY = PREFIX + "天晴了。"


def entry(i):
    return dict(id=str(i), title=f"雨巷{i}", author="笔名", intro=PREFIX,
                channel=hl.CHANNELS[1 + i % 2], expected=len(BODY), tags=["悬疑"])


def sample(n=6):
    return {"total": n, "entries": [entry(i + 1) for i in range(n)]}


class TestHotList(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.board = dict(date=DAY, total=6, entries=hl.board_rows(sample()))

    def cli(self, *args):
        stdout = io.StringIO()
        with patch.object(sys, "argv", ["hotlist.py", "--output", str(self.folder), *args]), \
             redirect_stdout(stdout):
            code = hl.main()
        return code, json.loads(stdout.getvalue())

    def test_default_list_never_reads_articles_or_exposes_cache(self):
        with patch.object(hl.fanqie, "run_browser", return_value=sample()) as browser, \
             patch.object(hl, "resolve") as read:
            code, result = self.cli()
            self.assertEqual(code, 0)
            self.assertEqual(result["total"], 6)
            self.assertNotIn("index", result)
            self.assertEqual(set(result["entries"][0]),
                             {"rank", "title", "author", "channel", "tags", "expected"})
            self.assertEqual(self.cli("--list-only")[1], result)
            browser.assert_called_once()
            read.assert_not_called()
        self.assertEqual([p.name for p in self.folder.rglob("*") if p.is_file()], ["榜单.json"])

    def test_follow_up_uses_the_displayed_channel_rank_and_reuses_the_file(self):
        args = ["--channel", "番茄高热"]
        with patch.object(hl.fanqie, "run_browser", return_value=sample()), \
             patch.object(hl, "resolve", return_value=("toutiao", BODY)) as read:
            _, listing = self.cli(*args)
            self.assertEqual([(r["rank"], r["title"]) for r in listing["entries"]],
                             [(1, "雨巷2"), (2, "雨巷4"), (3, "雨巷6")])
            code, selected = self.cli(*args, "--rank", "1")
            self.assertEqual(code, 0)
            self.assertEqual(selected["total"], 1)
            item = selected["entries"][0]
            self.assertEqual(item["title"], "雨巷2")
            dest = Path(item["file"])
            self.assertTrue(dest.is_absolute())
            self.assertEqual(dest.read_text(encoding="utf-8"), BODY + "\n")
            self.assertEqual(self.cli("--title", "巷2")[1]["entries"][0]["file"], str(dest))
            self.assertEqual(self.cli(*args)[1], listing)
            read.assert_called_once()

    def test_invalid_or_ambiguous_requests_never_fetch(self):
        for ranks, title in [([0], None), ([1, 7], None), (None, "雨巷"), (None, "不存在")]:
            with self.subTest(ranks=ranks, title=title), self.assertRaises(ValueError):
                hl.select_rows(self.board, "全部", ranks, title)

    def test_explicit_multi_selection_and_all(self):
        with patch.object(hl.fanqie, "run_browser", return_value=sample()), \
             patch.object(hl, "resolve", return_value=("fanqie", BODY)) as read:
            _, some = self.cli("--rank", "3", "1", "3")
            self.assertEqual([r["rank"] for r in some["entries"]], [3, 1])
            self.assertEqual(read.call_count, 2)
            _, all_rows = self.cli("--all")
            self.assertEqual(all_rows["total"], 6)
            self.assertEqual(read.call_count, 6)
            self.assertFalse(list(self.folder.rglob("*.html")))

    def test_partial_refresh_keeps_the_existing_board(self):
        hl.save(self.folder, self.board)
        with patch.object(hl.fanqie, "run_browser", return_value=sample() | {"total": 9}):
            with self.assertRaises(ValueError):
                hl.daily(self.folder, DAY, refresh=True)
            self.assertEqual(hl.daily(self.folder, DAY), self.board)

    def test_refresh_reorders_without_discarding_completed_files(self):
        with patch.object(hl, "resolve", return_value=("fanqie", BODY)):
            hl.collect(self.folder, self.board, hl.select_rows(self.board, "全部"))
        refreshed = sample()
        refreshed["entries"].reverse()
        refreshed["entries"][1]["intro"] = "不同的开头"
        with patch.object(hl.fanqie, "run_browser", return_value=refreshed):
            board = hl.daily(self.folder, DAY, refresh=True)
        self.assertEqual(board["entries"][0]["id"], "6")
        self.assertEqual(board["entries"][0]["rank"], 1)
        self.assertEqual(board["entries"][0]["status"], "complete")
        self.assertEqual(board["entries"][1]["status"], "pending")

    def test_continue_after_failure_and_retry_only_missing(self):
        def read(row):
            if row["id"] == "3":
                raise ValueError("页面不可用")
            return "toutiao", BODY
        with patch.object(hl, "resolve", side_effect=read):
            hl.collect(self.folder, self.board, hl.select_rows(self.board, "全部"))
        self.assertEqual(len(list(self.folder.glob("*.txt"))), 5)
        with patch.object(hl, "resolve", return_value=("toutiao", BODY)) as read:
            board = hl.daily(self.folder, DAY)
            hl.collect(self.folder, board, hl.select_rows(board, "全部"))
            read.assert_called_once()
            self.assertEqual(read.call_args.args[0]["id"], "3")
        self.assertEqual(len(list(self.folder.glob("*.txt"))), 6)

    def test_channel_filter_and_review_file(self):
        with patch.object(hl, "resolve", return_value=("toutiao", BODY + "？")):
            hl.collect(self.folder, self.board, hl.select_rows(self.board, "渠道高热"))
        rows = self.board["entries"]
        self.assertEqual([r["rank"] for r in rows if r["status"] == "review"], [1,3,5])
        self.assertEqual(len(list(self.folder.glob("*.review.txt"))), 3)
        self.assertFalse((self.folder / "index.html").exists())

    def test_generic_title_needs_exact_id_intro_and_count(self):
        row = entry(1)
        self.assertEqual(len(PREFIX), 200)
        article = {"url": "https://www.toutiao.com/article/1/", "title": "正文", "lines": [BODY]}
        with patch.object(hl.fanqie, "fetch", side_effect=HTTPError("", 404, "", {}, None)), \
             patch.object(hl.fanqie, "read_toutiao") as read:
            read.return_value = article
            self.assertEqual(hl.resolve(row), ("toutiao", BODY))
            for edit in [{"title": "别的故事"}, {"url": "https://www.toutiao.com/article/2/"},
                         {"lines": [BODY[:-1]]}, {"lines": ["错" + BODY[1:]]}]:
                read.return_value = article | edit
                with self.assertRaises(ValueError):
                    hl.resolve(row)

    def test_safe_filenames_and_no_overwrite(self):
        row = self.board["entries"][0]
        row["title"] = "<script>alert(1)</script>/../书名"
        with patch.object(hl, "resolve", return_value=("fanqie", BODY)):
            hl.collect(self.folder, self.board, hl.select_rows(self.board, "全部"))
            dest = self.folder / row["file"]
            self.assertEqual(dest.parent, self.folder)
            self.assertNotIn("/", row["file"])
            dest.write_text("我的笔记", encoding="utf-8")
            hl.collect(self.folder, self.board, hl.select_rows(self.board, "全部"))
            self.assertEqual(dest.read_text(encoding="utf-8"), "我的笔记")
            self.assertEqual(row["status"], "failed")


if __name__ == "__main__":
    unittest.main(verbosity=2)
