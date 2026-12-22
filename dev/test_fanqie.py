"""Offline regression tests for the single-chapter importer. All text is synthetic."""
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "short-story-skill/scripts"))
import fanqie

ITEM = "7644837723752104510"
URL = "https://fanqienovel.com/reader/" + ITEM
PREVIEW = "一只旧怀表落在雨水里。\n他弯下腰捡起来，表盖内侧刻着一个从没听过的陌生名字。"
END = "\n店主看了看，指向后院。"
SIZE = len((PREVIEW + END).replace("\n", ""))
GATE = '<div data-fanqie-type="pay_tag"></div>'


def page(html, size=SIZE, **kwargs):
    chapter = dict(itemId=ITEM, title="雨巷", content=html, chapterWordNumber=str(size),
                   isChapterLock=False, needPay=0)
    chapter.update(kwargs)
    data = json.dumps({"reader": {"chapterData": chapter}})
    return '<script>window.__INITIAL_STATE__ = ' + data + ';</script>'


class TestReader(unittest.TestCase):
    def test_complete_page_and_markup(self):
        html = page("<p>河 畔&amp;风</p><p>第二<br>行</p>", 7)
        with patch("fanqie.build_opener") as build:
            build.return_value.open.return_value = io.BytesIO(html.encode())
            info, web = fanqie.fetch(URL + "?share=123#footer")
            build.return_value.open.assert_called_once_with(URL, timeout=20)
        self.assertEqual(info["id"], ITEM)
        self.assertEqual(web, "河 畔&风\n第二\n行")
        self.assertEqual(fanqie.import_chapter(info, web), ("complete", web))

    def test_section_headings_count_with_their_paragraphs(self):
        html = page("<h1>序</h1><p>雨停了。</p><h2><b>次日</b></h2><p>晴。</p>" +
                    GATE + "<h2>推荐</h2>")
        info, web = fanqie.parse_page(html, ITEM)
        self.assertEqual(web, "序\n雨停了。\n次日\n晴。")
        self.assertEqual(info["web_paragraphs"], 4)

    def test_wrong_site_or_page(self):
        for url in ["file:///etc/passwd", URL + "/bad", URL.replace(".com/", ".com.example/")]:
            with self.assertRaises(ValueError):
                fanqie.fetch(url)
        for html in ["<p>验证</p>", page("<p>甲</p>", itemId="1"), page("<p>甲</p>", size=0)]:
            with self.assertRaises(ValueError):
                fanqie.parse_page(html, ITEM)

    def test_known_glyphs_and_unknown_font(self):
        style = "<style>font-family:DNMrHsV173Pd4pgy;src:url(dc027189e0ba4cd.woff2)</style>"
        html = page("<p>\ue521\ue55a\ue3e9雨中</p>", 5)
        self.assertEqual(fanqie.parse_page(style + html, ITEM)[1], "我们在雨中")
        for bad in [html, style + page("<p>\ue3f6</p>"), style + page("<p>\ue900</p>")]:
            with self.assertRaises(ValueError):
                fanqie.parse_page(bad, ITEM)

    def test_cutoff_overrides_count_and_ignores_text_after_gate(self):
        for html in [page("<p>甲乙</p>" + GATE + "<p>广告</p>", 2),
                     page("<p>甲乙</p>", 2, isChapterLock=True),
                     page("<p>甲乙</p>", 2, needPay=1)]:
            info, web = fanqie.parse_page(html, ITEM)
            self.assertEqual(fanqie.import_chapter(info, web, fanqie_only=True), ("preview", "甲乙"))
        parsed = fanqie.parse_page(page("<p>甲乙</p>", 20), ITEM)
        self.assertEqual(fanqie.import_chapter(*parsed, fanqie_only=True)[0], "unverified")


class TestBrowserFallback(unittest.TestCase):
    def setUp(self):
        self.info = {"id": ITEM, "title": "雨巷", "expected": SIZE, "locked": True}
        self.article = {
            "url": f"https://www.toutiao.com/article/{ITEM}/",
            "title": "雨巷", "lines": (PREVIEW + END).splitlines(),
        }

    def test_automatic_import_and_check(self):
        self.article["lines"][0] = "一只 旧怀表落在雨水里。"
        with patch.object(fanqie, "fetch", return_value=(self.info, PREVIEW)), \
             patch.object(fanqie, "read_toutiao", return_value=self.article) as read, \
             patch.object(sys, "argv", ["fanqie.py", URL, "--check"]), \
             redirect_stdout(io.StringIO()) as output:
            self.assertEqual(fanqie.main(), 0)
        read.assert_called_once_with(ITEM)
        result = json.loads(output.getvalue())
        self.assertEqual((result["status"], result["source"], result["chars"]),
                         ("complete", "toutiao", SIZE))
        self.assertEqual(result["source_url"], self.article["url"])
        self.assertNotIn("file", result)
        self.assertNotIn("怀表", output.getvalue())

    def test_zero_width_non_joiner_does_not_hide_missing_characters(self):
        full = PREVIEW + END.replace("店主", "店\u200c主")
        self.article["lines"] = full.splitlines()
        self.assertEqual(fanqie.verify_article(self.info, PREVIEW, self.article), full)
        self.assertEqual(fanqie.chapter_length(full, SIZE), SIZE)
        self.assertFalse(fanqie.count_matches(full[:-1], SIZE))

    def test_other_title_id_partial_and_same_size_impostor(self):
        for changes in [
            {"title": "雨巷续集"}, {"url": "https://www.toutiao.com/article/123/"},
            {"lines": [PREVIEW]}, {"lines": [PREVIEW + END[:-1]]},
            {"lines": [PREVIEW + END, "评论"]},
            {"lines": [(PREVIEW + END).replace("怀表", "手表")]},
            {"lines": [PREVIEW + END[:-1] + "\ue999"]}, {"lines": "坏格式"},
        ]:
            with self.subTest(changes=changes), \
                 patch.object(fanqie, "read_toutiao", return_value=self.article | changes):
                self.assertEqual(fanqie.import_chapter(self.info, PREVIEW), ("preview", PREVIEW))
                self.assertNotIn("source_url", self.info)

    def test_failure_keeps_only_the_original_preview(self):
        with patch.object(fanqie, "read_toutiao", side_effect=OSError("浏览器未启动")):
            self.assertEqual(fanqie.import_chapter(self.info, PREVIEW), ("preview", PREVIEW))
            self.assertIn("浏览器未启动", self.info["hint"])

    def test_no_browser_when_original_is_complete_or_fanqie_only(self):
        with patch.object(fanqie, "read_toutiao") as read:
            self.assertEqual(fanqie.import_chapter(self.info, PREVIEW, fanqie_only=True)[0], "preview")
            self.info["locked"] = False
            self.assertEqual(fanqie.import_chapter(self.info, PREVIEW + END)[0], "complete")
            read.assert_not_called()

    def test_truncated_without_gate(self):
        self.info["locked"] = False
        with patch.object(fanqie, "read_toutiao", return_value=self.article):
            self.assertEqual(fanqie.import_chapter(self.info, PREVIEW), ("complete", PREVIEW + END))


class TestJoin(unittest.TestCase):
    def test_overlap_across_punctuation_and_wraps(self):
        tail = PREVIEW[9:].replace("，", "\n") + END
        self.assertEqual(fanqie.join_source(PREVIEW, tail), PREVIEW + END)
        self.assertEqual(fanqie.join_source(PREVIEW, PREVIEW + END), PREVIEW + END)

    def test_unrelated_duplicate_or_short_overlap(self):
        for text in [END, PREVIEW, PREVIEW + END + PREVIEW + END, PREVIEW[-6:] + END]:
            with self.assertRaises(ValueError):
                fanqie.join_source(PREVIEW, text)

    def test_output_files_and_exit_codes(self):
        info = {"id": ITEM, "expected": SIZE, "locked": True}

        def run(*args):
            output = io.StringIO()
            with patch.object(fanqie, "read_toutiao", side_effect=ValueError("不可用")), \
                 patch.object(fanqie, "fetch", return_value=(info.copy(), PREVIEW)), \
                 patch.object(sys, "argv", ["fanqie.py", URL, *map(str, args)]), \
                 redirect_stdout(output), redirect_stderr(io.StringIO()):
                code = fanqie.main()
                return code, json.loads(output.getvalue()) if output.getvalue() else {}

        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "book.txt"
            source = Path(tmp) / "source.txt"
            self.assertEqual(run("--check")[1]["status"], "preview")
            self.assertEqual(run("-o", dest)[0], 2)
            self.assertFalse(dest.exists())
            run("--preview", "-o", dest)
            self.assertEqual((Path(tmp) / "book.preview.txt").read_text().strip(), PREVIEW)
            source.write_text(PREVIEW + END[:-2], encoding="utf-8")
            self.assertEqual(run("-o", dest, "--source", source)[0], 2)
            self.assertFalse(dest.exists())
            self.assertTrue((Path(tmp) / "book.review.txt").is_file())
            source.write_text(PREVIEW + END, encoding="utf-8-sig")
            self.assertEqual(run("-o", dest, "--source", source)[0], 0)
            self.assertEqual(dest.read_text(encoding="utf-8"), PREVIEW + END + "\n")
            dest.write_text("保留旧文件", encoding="utf-8")
            self.assertEqual(run("-o", dest, "--source", source)[0], 1)
            self.assertEqual(dest.read_text(encoding="utf-8"), "保留旧文件")


if __name__ == "__main__":
    unittest.main(verbosity=2)
