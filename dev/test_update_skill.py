"""Offline update and migration tests with an isolated multi-skill Git history."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ink-update/scripts"))
import update_skill as updater


class UpdateTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.project = self.root / "writing"
        self.home = self.root / "user"
        self.local = self.project / ".agents/skills"
        self.shared = self.home / ".agents/skills"
        self.repo = self.root / "upstream"
        self.repo.mkdir()
        self.git("init", "-q", "-b", "main")
        for name in updater.SKILLS:
            folder = self.repo / name
            folder.mkdir()
            (folder / "SKILL.md").write_text("old " + name)
        (self.repo / "ink-write/prompts").mkdir()
        (self.repo / "ink-write/prompts/writer.md").write_text("original")
        (self.repo / "ink-write/removed.md").touch()
        self.old = self.commit("initial")
        self.install("ink-write")
        self.install("ink-write", self.shared)
        (self.repo / "ink-write/removed.md").unlink()
        (self.repo / "ink-write/temporary.md").touch()
        self.commit("temporary change")
        (self.repo / "ink-write/temporary.md").unlink()
        self.write_head = self.change("ink-write")
        (self.repo / "README.md").touch()
        self.commit("README only")
        remote = patch.object(updater, "REPOSITORY", str(self.repo))
        remote.start()
        self.addCleanup(remote.stop)

    def install(self, name, parent=None):
        return shutil.copytree(self.repo / name, (parent or self.local) / name)

    def git(self, *args):
        return subprocess.check_output(
            ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
             "-c", "commit.gpgsign=false", *args], cwd=self.repo, text=True).strip()

    def commit(self, message):
        self.git("add", "-A")
        self.git("commit", "-qm", message)
        return self.git("rev-parse", "HEAD")[:12]

    def change(self, name):
        (self.repo / name / "SKILL.md").write_text("new " + name)
        return self.commit("update " + name)

    def lock(self, source=updater.SOURCE):
        lock = self.project / "skills-lock.json"
        entry = {"source": source, "sourceType": "github", "skillPath": "ink-write/SKILL.md"}
        lock.write_text(json.dumps({"skills": {"ink-write": entry}}))
        return lock

    def test_check_and_apply_only_installed_skills(self):
        manuscript = self.project / "全文.txt"
        manuscript.write_text("draft")
        other = self.local / "ink-other"
        other.mkdir()
        (other / "SKILL.md").write_text("other")
        self.install("ink-update")
        update_head = self.change("ink-update")
        before = updater.update(self.project)["skills"]
        self.assertEqual(set(before), {"ink-write", "ink-update"})
        self.assertEqual(before["ink-write"]["status"], "available")
        self.assertEqual(before["ink-write"]["current"], self.old)
        self.assertEqual(before["ink-write"]["latest"], self.write_head)
        self.assertEqual(before["ink-write"]["changes"], ["update ink-write", "temporary change"])
        self.assertEqual(before["ink-update"]["latest"], update_head)
        self.assertEqual(updater.files(self.local / "ink-write"), updater.files(self.shared / "ink-write"))
        result = updater.update(self.project, apply=True)
        for name in before:
            self.assertEqual(result["skills"][name]["status"], "updated")
            self.assertEqual(updater.files(self.local / name), updater.files(self.repo / name))
        self.assertFalse((self.local / "ink-fanqie").exists())
        self.assertEqual((self.shared / "ink-write/SKILL.md").read_text(), "old ink-write")
        self.assertEqual((other / "SKILL.md").read_text(), "other")
        self.assertEqual(manuscript.read_text(), "draft")
        with patch.object(updater, "replace") as replace:
            check = updater.update(self.project, apply=True)
            self.assertTrue(all(r["status"] == "up_to_date" for r in check["skills"].values()))
            replace.assert_not_called()

    def test_global_is_explicit_and_project_never_falls_back(self):
        shutil.rmtree(self.local)
        with patch.object(Path, "home", return_value=self.home):
            with self.assertRaises(ValueError):
                updater.update(self.project, apply=True)
            with self.assertRaises(ValueError):
                updater.update(self.home, apply=True)
            result = updater.update(self.home, global_scope=True, apply=True)
            self.assertEqual(result["scope"], "global")
            self.assertEqual(result["skills"]["ink-write"]["status"], "updated")

    def test_prompts_preserved_while_other_skills_update(self):
        prompt = self.local / "ink-write/prompts/writer.md"
        prompt.write_text("custom")
        self.install("ink-update")
        self.install("ink-fanqie")
        self.change("ink-fanqie")
        result = updater.update(self.project, apply=True)
        self.assertEqual(updater.exit_code(result), 2)
        self.assertEqual(result["skills"]["ink-write"]["status"], "modified")
        self.assertEqual(result["skills"]["ink-fanqie"]["status"], "updated")
        self.assertEqual(result["skills"]["ink-update"]["status"], "up_to_date")
        self.assertEqual(prompt.read_text(), "custom")
        (self.local / "ink-fanqie/notes.txt").write_text("keep")
        self.assertEqual(updater.update(self.project)["skills"]["ink-fanqie"]["status"], "modified")

    def test_legacy_only_and_mixed_installations(self):
        legacy = self.local / "short-story-skill"
        (self.local / "ink-write").rename(legacy)
        prompt = legacy / "prompts/writer.md"
        prompt.write_text("custom")
        lock = self.project / "skills-lock.json"
        lock.write_text('{"skills":{"short-story-skill":{"source":"RicLumen/inkforge"}}}')
        original = lock.read_bytes()
        with patch.object(updater, "run") as run:
            result = updater.update(self.project, apply=True)
            run.assert_not_called()
        self.assertEqual(result["skills"], {})
        self.assertEqual(updater.exit_code(result), 2)
        self.assertIn("prompts/", result["migration"]["hint"])
        self.assertFalse((self.local / "ink-write").exists())
        self.install("ink-update")
        self.change("ink-update")
        mixed = updater.update(self.project, apply=True)
        self.assertIn("migration", mixed)
        self.assertEqual(mixed["skills"]["ink-update"]["status"], "updated")
        self.assertEqual(prompt.read_text(), "custom")
        self.assertEqual(lock.read_bytes(), original)

    def test_unrelated_source_is_not_updated(self):
        self.lock("other/inkforge")
        result = updater.update(self.project, apply=True)
        self.assertEqual(updater.exit_code(result), 1)
        self.assertEqual((self.local / "ink-write/SKILL.md").read_text(), "old ink-write")

    def test_symlink_to_global_is_not_a_project_install(self):
        target = self.local / "ink-write"
        shutil.rmtree(target)
        target.symlink_to(self.shared / target.name, target_is_directory=True)
        result = updater.update(self.project, apply=True)
        self.assertEqual(result["skills"]["ink-write"]["status"], "failed")
        self.assertEqual((target / "SKILL.md").read_text(), "old ink-write")

    def test_restore_only_browser_skill_on_dependency_failure(self):
        target = self.install("ink-fanqie")
        modules = target / updater.BROWSER / "node_modules"
        modules.mkdir(parents=True)
        (modules / "cached").touch()
        browser = self.repo / "ink-fanqie" / updater.BROWSER
        browser.mkdir(parents=True)
        (browser / "package-lock.json").touch()
        self.commit("browser")
        execute = updater.run

        def fail_npm(cwd, *args):
            if args[0] == "npm":
                raise ValueError("npm failed")
            return execute(cwd, *args)

        with patch.object(updater, "run", side_effect=fail_npm):
            result = updater.update(self.project, apply=True)
        self.assertEqual(result["skills"]["ink-fanqie"]["hint"], "npm failed")
        self.assertEqual(result["skills"]["ink-write"]["status"], "updated")
        self.assertEqual((target / "SKILL.md").read_text(), "old ink-fanqie")
        self.assertTrue((modules / "cached").is_file())

    def test_installer_result_verified_and_lock_restored(self):
        lock = self.lock()
        before = lock.read_bytes()
        target = self.local / "ink-write"

        def partial_update(*args):
            (target / "SKILL.md").unlink()
            lock.write_text("{}")

        with patch.object(updater, "managed_update", side_effect=partial_update):
            result = updater.update(self.project, apply=True)
        self.assertIn("安装结果", result["skills"]["ink-write"]["hint"])
        self.assertEqual(lock.read_bytes(), before)
        self.assertEqual(updater.files(target), updater.files(self.shared / "ink-write"))

    def test_installer_filter_matches_only_selected_skill_and_scope(self):
        for name in updater.SKILLS:
            for flag, scope in [("-p", "project"), ("-g", "global")]:
                response = [{"name": name, "scope": scope, "status": "updated"}]
                with patch.object(updater, "run", return_value=json.dumps(response)) as run:
                    updater.managed_update(self.project, scope == "global", name)
                    args = run.call_args.args
                    self.assertIn(flag, args)
                    self.assertEqual(args[args.index("update") + 1], name)
                    self.assertEqual(args[args.index("--source") + 1], updater.SOURCE)


if __name__ == "__main__":
    unittest.main(verbosity=2)
