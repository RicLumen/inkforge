#!/usr/bin/env python3
"""Check each installable skill in isolation and validate the README's local links."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ("ink-write", "ink-fanqie", "ink-update")
PATH = re.compile(r"(?:references|prompts|scripts)/(?:[\w.-]+/)*[\w.-]+\.(?:md|py|cjs|json)")
LINK = re.compile(r"\]\(([^)\s]+)\)")
NUMBERS = {
    "prompts/writer.md": ["500", "1000", "15%"],
    "prompts/conceiver.md": ["500", "1000"],
    "prompts/reviewer.md": ["500", "15%"],
}
failures = []


def check_links(doc, root):
    text = doc.read_text(encoding="utf-8")
    for link in LINK.findall(text):
        path = link.split("#")[0]
        if not path or "://" in path:
            continue
        dest = (doc.parent / path).resolve()
        if root not in dest.parents or not dest.exists():
            failures.append(f"{doc.relative_to(ROOT)}: 无效链接 {link}")
    if root != ROOT:
        for path in PATH.findall(text):
            if not (root / path).is_file():
                failures.append(f"{doc.relative_to(ROOT)}: 技能内找不到 {path}")


check_links(ROOT / "README.md", ROOT)
for name in SKILLS:
    root = ROOT / name
    entry = root / "SKILL.md"
    if not entry.is_file():
        failures.append(f"缺少 {name}/SKILL.md")
        continue
    header = entry.read_text(encoding="utf-8").split("---", 2)
    if (len(header) != 3 or header[0] or f"name: {name}" not in header[1].splitlines()
            or not re.search(r"^description: \S", header[1], re.M)):
        failures.append(f"{name}/SKILL.md: 技能名或描述错误")
    for doc in root.rglob("*.md"):
        if "node_modules" not in doc.parts:
            check_links(doc, root)

writer = ROOT / "ink-write"
for prompt, nums in NUMBERS.items():
    if not (writer / prompt).exists() or not (writer / "SKILL.md").exists():
        failures.append(f"无法核对 {prompt}")
        continue
    text = (writer / prompt).read_text(encoding="utf-8")
    for number in nums:
        if number not in text or number not in (writer / "SKILL.md").read_text(encoding="utf-8"):
            failures.append(f"{prompt}: 数字 {number} 与 SKILL.md 不一致")
for msg in failures:
    print(f"FAIL: {msg}")
print("OK" if not failures else f"{len(failures)} 项失败")
raise SystemExit(bool(failures))
