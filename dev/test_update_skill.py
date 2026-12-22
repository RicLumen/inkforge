"""Exercise the updater against a disposable Git history. No network or real installs."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "short-story-skill/scripts"))
import update_skill as updater


class UpdateTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.project = self.root / "writing"
        self.home = self.root / "user"
        self.repo = self.root / "upstream"
        self.repo.mkdir()
        self.git("init", "-q", "-b", "main")
        self.source = self.repo / updater.NAME
        self.source.mkdir()
        (self.source / "SKILL.md").write_text("old")
        (self.source / "removed.md").write_text("old")
        self.old = self.commit("initial")
        self.target = self.project / ".agents/skills" / updater.NAME
        self.global_target = self.home / ".agents/skills" / updater.NAME
        shutil.copytree(self.source, self.target)
        shutil.copytree(self.source, self.global_target)
        (self.source / "removed.md").unlink()
        (self.source / "temporary.md").touch()
        self.commit("temporary change")
        (self.source / "temporary.md").unlink()
        (self.source / "SKILL.md").write_text("new")
        self.new = self.commit("update writing rules")
        (self.repo / "README.md").touch()
        self.commit("README only")
        remote = patch.object(updater, "REPOSITORY", str(self.repo))
        remote.start()
        self.addCleanup(remote.stop)

    def git(self, *args):
        return subprocess.check_output(
            ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
             "-c", "commit.gpgsign=false", *args], cwd=self.repo, text=True).strip()

    def commit(self, message):
        self.git("add", "-A")
        self.git("commit", "-qm", message)
        return self.git("rev-parse", "HEAD")[:12]

    def lock(self, source=updater.SOURCE):
        lock = self.project / "skills-lock.json"
        entry = {"source": source, "sourceType": "github", "skillPath": f"{updater.NAME}/SKILL.md"}
        lock.write_text(json.dumps({"skills": {updater.NAME: entry}}))
        return lock

    def test_check_is_read_only_then_apply_only_to_project(self):
        manuscript = self.project / "全文.txt"
        manuscript.write_text("chapter")
        other = self.target.parent / "other"
        other.mkdir()
        (other / "SKILL.md").write_text("other")
        result = updater.update(self.project)
        self.assertEqual(result["status"], "available")
        self.assertEqual((result["current"], result["latest"]), (self.old, self.new))
        self.assertEqual(result["changes"], ["update writing rules", "temporary change"])
        self.assertEqual(updater.files(self.target), updater.files(self.global_target))
        result = updater.update(self.project, apply=True)
        self.assertEqual(result["status"], "updated")
        self.assertEqual(updater.files(self.target), updater.files(self.source))
        self.assertEqual((self.global_target / "SKILL.md").read_text(), "old")
        self.assertEqual((other / "SKILL.md").read_text(), "other")
        self.assertEqual(manuscript.read_text(), "chapter")
        with patch.object(updater, "replace") as replace:
            self.assertEqual(updater.update(self.project, apply=True)["status"], "up_to_date")
            replace.assert_not_called()

    def test_global_is_explicit_and_project_never_falls_back(self):
        shutil.rmtree(self.target)
        with patch.object(Path, "home", return_value=self.home):
            with self.assertRaises(ValueError):
                updater.update(self.project, apply=True)
            with self.assertRaises(ValueError):
                updater.update(self.home, apply=True)
            self.assertEqual((self.global_target / "SKILL.md").read_text(), "old")
            result = updater.update(self.home, global_scope=True, apply=True)
            self.assertEqual(result["scope"], "global")
            self.assertEqual(updater.files(self.global_target), updater.files(self.source))

    def test_user_edits_and_added_files_block_replacement(self):
        for name in ("SKILL.md", "notes.txt"):
            with self.subTest(name=name):
                dest = self.target / name
                dest.write_text("keep")
                self.assertEqual(updater.update(self.project, apply=True)["status"], "modified")
                self.assertEqual(dest.read_text(), "keep")
                dest.unlink()
                (self.target / "SKILL.md").write_text("old")

    def test_unrelated_source_is_not_updated(self):
        self.lock("other/inkforge")
        with self.assertRaises(ValueError):
            updater.update(self.project, apply=True)

    def test_symlink_to_global_is_not_a_project_install(self):
        shutil.rmtree(self.target)
        self.target.symlink_to(self.global_target, target_is_directory=True)
        with self.assertRaises(ValueError):
            updater.update(self.project, apply=True)

    def test_runtime_files_and_restore_when_dependencies_fail(self):
        modules = self.target / updater.BROWSER / "node_modules"
        modules.mkdir(parents=True)
        (modules / "cached").touch()
        (self.source / updater.BROWSER).mkdir(parents=True)
        (self.source / updater.BROWSER / "package-lock.json").touch()
        self.commit("browser")
        execute = updater.run

        def fail_npm(cwd, *args):
            if args[0] == "npm":
                raise ValueError("npm failed")
            return execute(cwd, *args)

        with patch.object(updater, "run", side_effect=fail_npm):
            with self.assertRaisesRegex(ValueError, "npm failed"):
                updater.update(self.project, apply=True)
        self.assertEqual((self.target / "SKILL.md").read_text(), "old")
        self.assertTrue((modules / "cached").is_file())

    def test_installer_result_verified_and_lock_restored(self):
        lock = self.lock()
        before = lock.read_bytes()

        def partial_update(*args):
            (self.target / "SKILL.md").unlink()
            lock.write_text("{}")

        with patch.object(updater, "managed_update", side_effect=partial_update):
            with self.assertRaisesRegex(ValueError, "安装结果"):
                updater.update(self.project, apply=True)
        self.assertEqual(lock.read_bytes(), before)
        self.assertEqual(updater.files(self.target), updater.files(self.global_target))

    def test_installer_filter_matches_only_inkforge_and_scope(self):
        for flag, scope in [("-p", "project"), ("-g", "global")]:
            response = [{"name": updater.NAME, "scope": scope, "status": "updated"}]
            with patch.object(updater, "run", return_value=json.dumps(response)) as run:
                updater.managed_update(self.project, scope == "global")
                args = run.call_args.args
                self.assertIn(flag, args)
                self.assertEqual(args[args.index("update") + 1], updater.NAME)
                self.assertEqual(args[args.index("--source") + 1], updater.SOURCE)


if __name__ == "__main__":
    unittest.main(verbosity=2)
