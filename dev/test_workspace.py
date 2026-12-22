"""Tests for isolated per-story Markdown workspaces."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ink-write/scripts"))
import story_workspace


class WorkspaceTests(unittest.TestCase):
    def test_init_creates_separate_markdown_workspace(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = story_workspace.create_workspace("婚礼 / 反转", Path(temp) / "小说")
            self.assertEqual(folder.name, "2026-12-22-婚礼-反转")
            self.assertTrue((folder / "全文.md").is_file())
            self.assertTrue((folder / "状态卡.md").is_file())
            self.assertTrue((folder / "参考").is_dir())
            self.assertTrue((folder / "评审").is_dir())
            self.assertFalse((Path(temp) / "全文.md").exists())

    def test_duplicate_title_gets_suffix(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "小说"
            first = story_workspace.create_workspace("同名", root)
            second = story_workspace.create_workspace("同名", root)
            self.assertNotEqual(first, second)
            self.assertTrue(second.name.endswith("-2"))

    def test_migrate_root_moves_markdown_and_legacy_text(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "全文.txt").write_text("正文", encoding="utf-8")
            (root / "状态卡.md").write_text("状态", encoding="utf-8")
            folder = story_workspace.migrate_root(root, root / "小说")
            self.assertEqual((folder / "全文.md").read_text(), "正文")
            self.assertEqual((folder / "状态卡.md").read_text(), "状态")
            self.assertFalse((root / "全文.txt").exists())
            self.assertFalse((root / "状态卡.md").exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
