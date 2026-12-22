"""Offline tests for the daily board and per-story checks."""
import sys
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

    def test_partial_refresh_keeps_the_existing_board(self):
        hl.save(self.folder, self.board)
        with patch.object(hl.fanqie, "run_browser", return_value=sample() | {"total": 9}):
            with self.assertRaises(ValueError):
                hl.daily(self.folder, DAY, refresh=True)
            self.assertEqual(hl.daily(self.folder, DAY), self.board)

    def test_refresh_reorders_without_discarding_completed_files(self):
        with patch.object(hl, "resolve", return_value=("fanqie", BODY)):
            hl.collect(self.folder, self.board)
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
            hl.collect(self.folder, self.board)
        self.assertEqual(len(list(self.folder.glob("*.txt"))), 5)
        with patch.object(hl, "resolve", return_value=("toutiao", BODY)) as read:
            board = hl.daily(self.folder, DAY)
            hl.collect(self.folder, board)
            read.assert_called_once()
            self.assertEqual(read.call_args.args[0]["id"], "3")
        self.assertEqual(len(list(self.folder.glob("*.txt"))), 6)

    def test_channel_filter_and_review_file(self):
        with patch.object(hl, "resolve", return_value=("toutiao", BODY + "？")):
            hl.collect(self.folder, self.board, "渠道高热")
        rows = self.board["entries"]
        self.assertEqual([r["rank"] for r in rows if r["status"] == "review"], [1,3,5])
        self.assertEqual(len(list(self.folder.glob("*.review.txt"))), 3)
        self.assertNotIn(BODY, (self.folder / "index.html").read_text())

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

    def test_escaped_titles_and_no_overwrite(self):
        row = self.board["entries"][0]
        row["title"] = "<script>alert(1)</script>/../书名"
        with patch.object(hl, "resolve", return_value=("fanqie", BODY)):
            hl.collect(self.folder, self.board)
            dest = self.folder / row["file"]
            self.assertEqual(dest.parent, self.folder)
            self.assertIn("&lt;script&gt;", hl.render(self.board))
            dest.write_text("我的笔记", encoding="utf-8")
            hl.collect(self.folder, self.board)
            self.assertEqual(dest.read_text(encoding="utf-8"), "我的笔记")
            self.assertEqual(row["status"], "failed")


if __name__ == "__main__":
    unittest.main(verbosity=2)
