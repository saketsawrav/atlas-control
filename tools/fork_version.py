"""Writes this fork's version and its notes: python3 tools/fork_version.py THEIR_VERSION OUR_VERSION"""
import json
import re
import sys

theirs, ours = sys.argv[1:]

with open("package.json") as f:
    text = f.read()
new, count = re.subn(rf'("version":\s*"){re.escape(theirs)}"', rf'\g<1>{ours}"', text, count=1)
if not count:
    sys.exit(f"package.json does not say {theirs}")
with open("package.json", "w") as f:
    f.write(new)

with open("package-lock.json") as f:
    lock = json.load(f)
lock["version"] = lock["packages"][""]["version"] = ours
with open("package-lock.json", "w") as f:
    f.write(json.dumps(lock, indent=2, ensure_ascii=False) + "\n")

with open("CHANGELOG.md") as f:
    log = f.read()
section = re.search(rf"^## {re.escape(theirs)}\n(.*?)(?=^## |\Z)", log, re.M | re.S)
if not section:
    sys.exit(f"CHANGELOG.md has nothing about {theirs}")
# The panel only shows a list that begins right after the title
notes = f"## {ours}\n\n- Version {theirs} of Atlas Control, with the additions of this fork (FORK.md).\n{section[1].strip()}\n\n"
with open("CHANGELOG.md", "w") as f:
    f.write(log[:section.start()] + notes + log[section.start():])
