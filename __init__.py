"""Mosaic: design direction for Hermes.

The plugin is deliberately focused: reference families, a design director,
a deterministic forge, and a measured browser gate. It does not fetch
references or publish anything; the visual gate renders a page the caller
already built and reports its own evidence.
"""

from __future__ import annotations

import logging
from pathlib import Path

logger = logging.getLogger(__name__)

from .mosaic_version import __version__

TOOLSET = "mosaic"
ROOT = Path(__file__).resolve().parent


def _skill_meta(skill_md: Path) -> tuple[str, str]:
    """Read name and description from a SKILL.md frontmatter block."""
    name, description = skill_md.parent.name, ""
    try:
        text = skill_md.read_text(encoding="utf-8")
    except OSError:
        return name, description
    if not text.startswith("---"):
        return name, description
    block = text.split("---", 2)[1] if text.count("---") >= 2 else ""
    for line in block.splitlines():
        key, _, value = line.partition(":")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if not value:
            continue
        if key == "name":
            name = value
        elif key == "description":
            description = value
    return name, description


def register(ctx) -> None:
    from .mosaic_tools import TOOL_SPECS

    for spec in TOOL_SPECS:
        def tool_handler(args: dict, _run=spec["handler"], **_kw) -> str:
            return _run(args or {})

        ctx.register_tool(
            name=spec["name"],
            toolset=TOOLSET,
            schema=spec["schema"],
            handler=tool_handler,
            description=spec["description"],
            emoji=spec.get("emoji", "🎛️"),
        )

    # A catalog install otherwise delivers tools but none of the skills the
    # listing advertises. Hermes needs the SKILL.md path, not its text.
    for skill_md in sorted((ROOT / "skills").glob("*/SKILL.md")):
        name, description = _skill_meta(skill_md)
        ctx.register_skill(name=name, path=str(skill_md), description=description)


__all__ = ["register", "__version__"]
