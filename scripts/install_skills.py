#!/usr/bin/env python3
"""Copy the bundled Mosaic skills into the active Hermes skills tree."""
from __future__ import annotations

import shutil
from pathlib import Path

try:
    from hermes_constants import get_hermes_home
except ImportError:  # standalone fallback
    def get_hermes_home() -> Path:
        return Path.home() / ".hermes"

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "skills"
DEST = get_hermes_home() / "skills" / "web-design"


def main() -> int:
    if not SOURCE.is_dir():
        print(f"missing skills directory: {SOURCE}")
        return 1
    DEST.mkdir(parents=True, exist_ok=True)
    count = 0
    for skill in sorted(SOURCE.iterdir()):
        if not skill.is_dir() or not (skill / "SKILL.md").is_file():
            continue
        target = DEST / skill.name
        # Do not remove a folder this script did not create; merge the bundled
        # files into an existing skill so a customised copy is not destroyed.
        shutil.copytree(skill, target, dirs_exist_ok=True)
        count += 1
    print(f"installed {count} Mosaic skills into {DEST}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
