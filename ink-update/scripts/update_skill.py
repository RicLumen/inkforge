#!/usr/bin/env python3
"""Check the installed InkForge skills and update each independently on request."""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SKILLS = ("ink-write", "ink-fanqie", "ink-update")
LEGACY = "short-story-skill"
AGENT_DIRS = (".agents", ".claude", ".codex")
SOURCE = "RicLumen/inkforge"
REPOSITORY = f"https://github.com/{SOURCE}.git"
BROWSER = Path("scripts/browser")


def run(cwd, *args):
    executable = shutil.which(args[0])
    if not executable:
        raise ValueError(f"找不到 {args[0]}，请先安装所需工具。")
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
        env.pop(key, None)
    return subprocess.run([executable, *args[1:]], cwd=cwd, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", check=True, timeout=120,
                          env=env).stdout.strip()


def installation(root, global_scope, name):
    candidates = [root / d / "skills" / name for d in AGENT_DIRS]
    paths = {p.resolve() for p in candidates if (p / "SKILL.md").is_file()}
    if not paths:
        return None
    if len(paths) != 1 or not paths.issubset(candidates):
        raise ValueError("存在多个安装副本或链接指向范围外，请先核对安装位置。")
    lock = root / (".agents/.skill-lock.json" if global_scope else "skills-lock.json")
    if lock.is_symlink():
        raise ValueError("安装记录指向其他位置，未执行更新。")
    entry = json.loads(lock.read_text(encoding="utf-8"))["skills"].get(name) if lock.exists() else None
    if entry is not None:
        if (entry.get("source", "").lower() != SOURCE.lower() or entry.get("sourceType") != "github"
                or entry.get("skillPath") != f"{name}/SKILL.md" or entry.get("ref") not in (None, "main")):
            raise ValueError("安装来源或分支与 InkForge 主分支不符，未更改。")
    return paths.pop(), lock if entry is not None else None


def files(folder):
    """Compare source files only, including user additions but not runtime caches."""
    result = {}
    def fail(error):
        raise error

    for current, dirs, names in os.walk(folder, onerror=fail):
        base = Path(current)
        if "__pycache__" in dirs:
            dirs.remove("__pycache__")
        if base == folder / BROWSER and "node_modules" in dirs:
            dirs.remove("node_modules")
        for name in dirs + names:
            if (base / name).is_symlink():
                raise ValueError(f"技能内有符号链接，请核对 {(base / name).relative_to(folder)}。")
        for name in names:
            path = base / name
            result[path.relative_to(folder)] = path.read_bytes().replace(b"\r\n", b"\n")
    return result


def previous_version(repo, name, local):
    # Also recognize older copies installed by hand without skills-lock.json.
    history = run(repo, "git", "log", "--format=%H", "--", name).splitlines()
    for commit in history[1:]:
        run(repo, "git", "restore", "--source", commit, "--staged", "--worktree", "--", name)
        if files(repo / name) == local:
            return commit
    return None


def managed_update(root, global_scope, name):
    # Let the same installer maintain the lock file and the agent links.
    result = json.loads(run(root, "npx", "--yes", "skills@1.12.1", "update", name,
                            "-g" if global_scope else "-p", "--source", SOURCE, "-y", "--json"))
    scope = "global" if global_scope else "project"
    if (len(result) != 1 or result[0].get("name") != name or result[0].get("scope") != scope
            or result[0].get("status") != "updated"):
        raise ValueError("安装工具未能更新指定的 InkForge。")


def replace(root, target, lock, global_scope, source, expected):
    # Keep a recoverable copy until the installed files and browser tools pass verification.
    staging = Path(tempfile.mkdtemp(prefix=".inkforge-", dir=target.parent))
    backup = staging / "previous"
    try:
        if lock:
            shutil.copy2(lock, staging / "lock")
            shutil.copytree(target, backup, symlinks=True)
        else:
            shutil.copytree(source, staging / "next")
            target.rename(backup)
    except (Exception, KeyboardInterrupt):
        shutil.rmtree(staging, ignore_errors=True)
        raise
    try:
        if lock:
            managed_update(root, global_scope, target.name)
        else:
            (staging / "next").rename(target)
        if files(target) != expected:
            raise ValueError("安装结果与刚检查的版本不一致，请重新检查更新。")
        browser = target / BROWSER
        if (target.name == "ink-fanqie" and (backup / BROWSER / "node_modules").is_dir()
                and (browser / "package-lock.json").is_file()):
            run(browser, "npm", "ci", "--ignore-scripts", "--no-audit", "--no-fund")
    except (Exception, KeyboardInterrupt):
        try:
            if target.exists():
                target.rename(staging / "incomplete")
            backup.rename(target)
            if lock:
                shutil.copy2(staging / "lock", lock)
        except OSError as exc:
            raise ValueError(f"自动恢复未完成，请保留备份目录 {staging}") from exc
        shutil.rmtree(staging, ignore_errors=True)
        raise
    shutil.rmtree(staging, ignore_errors=True)


def check_one(repo, root, name, global_scope, apply):
    installed = installation(root, global_scope, name)
    if not installed:
        return None
    target, lock = installed
    local = files(target)
    source = repo / name
    if not (source / "SKILL.md").is_file():
        raise ValueError("上游缺少技能入口，未执行更新。")
    latest = files(source)
    head = run(repo, "git", "log", "-1", "--format=%H", "--", name)
    result = {"path": str(target), "latest": head[:12]}
    if local == latest:
        return dict(result, status="up_to_date", current=head[:12])

    # The history search touches only this path in the disposable clone.
    try:
        old = previous_version(repo, name, local)
    finally:
        run(repo, "git", "restore", "--source", "HEAD", "--staged", "--worktree", "--", name)
    if not old:
        return dict(result, status="modified", hint="本地文件与官方版本不一致，已保留原文件。")
    result["current"] = old[:12]
    result["changes"] = run(repo, "git", "log", "--no-merges", "-5", "--format=%s",
                            f"{old}..HEAD", "--", name).splitlines()
    if not apply:
        return dict(result, status="available")
    if installation(root, global_scope, name) != installed or files(target) != local:
        raise ValueError("检查期间安装有变动，请重新检查。")
    replace(root, target, lock, global_scope, source, latest)
    return dict(result, status="updated", previous=old[:12], current=head[:12])


def update(root, *, global_scope=False, apply=False):
    root = root.resolve()
    if not global_scope and root == Path.home().resolve():
        raise ValueError("请从小说项目根目录运行。更新全局安装需明确指定 --global。")
    folders = [root / d / "skills" for d in AGENT_DIRS]
    results = {}
    report = {"scope": "global" if global_scope else "project", "skills": results}
    legacy = [str(f / LEGACY) for f in folders if (f / LEGACY / "SKILL.md").is_file()]
    if legacy:
        report["migration"] = {
            "paths": legacy,
            "hint": "保留旧版 short-story-skill。请先备份 prompts/，按需安装新技能，再手动合并自定义提示词。",
        }
    installed = [name for name in SKILLS if any((f / name / "SKILL.md").is_file() for f in folders)]
    if not installed:
        if legacy:
            return report
        raise ValueError("指定范围内未找到 InkForge，请核对安装位置。")
    with tempfile.TemporaryDirectory(prefix="inkforge-check-") as temp:
        repo = Path(temp) / "upstream"
        run(temp, "git", "clone", "--quiet", "--single-branch", "--no-tags",
            "--branch", "main", REPOSITORY, str(repo))
        for name in installed:
            try:
                result = check_one(repo, root, name, global_scope, apply)
                if not result:
                    raise ValueError("检查期间安装位置发生变化。")
                results[name] = result
            except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
                results[name] = {"status": "failed", "hint": str(exc)}
    return report


def exit_code(report):
    statuses = {item["status"] for item in report["skills"].values()}
    if "failed" in statuses:
        return 1
    return 2 if not statuses or "modified" in statuses else 0


def main():
    parser = argparse.ArgumentParser(description="检查 InkForge 更新。默认只检查当前项目。")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", dest="apply", action="store_false", help="只检查更新（默认）")
    mode.add_argument("--apply", action="store_true", help="安装更新")
    parser.set_defaults(apply=False)
    parser.add_argument("--global", dest="global_scope", action="store_true", help="仅操作全局安装")
    args = parser.parse_args()
    try:
        result = update(Path.home() if args.global_scope else Path.cwd(), **vars(args))
    except subprocess.CalledProcessError as exc:
        print(f"{Path(exc.cmd[0]).name} 执行失败，未确认更新。{exc.stderr.strip()[-300:]}", file=sys.stderr)
        return 1
    except (OSError, ValueError, KeyError, subprocess.TimeoutExpired) as exc:
        print(f"检查或更新失败：{exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return exit_code(result)


if __name__ == "__main__":
    raise SystemExit(main())
