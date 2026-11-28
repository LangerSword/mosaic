#!/usr/bin/env python3
"""Capture real Mosaic site sections for the Klieg site film."""
from __future__ import annotations

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

OUT = Path("/home/lakshaya/projects/mosaic/demo/site-film/shots")
URL = "http://127.0.0.1:4322/"
SECTIONS = [
    ("hero", "top"),
    ("director", "director"),
    ("forge", "forge"),
    ("materials", "materials"),
    ("taste", "taste"),
    ("visual", "visual"),
    ("components", "components"),
    ("evidence", "evidence"),
]


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"])
        page = browser.new_page(viewport={"width": 1920, "height": 1080}, device_scale_factor=1)
        page.goto(URL, wait_until="networkidle", timeout=30000)
        page.wait_for_timeout(1200)
        for name, anchor in SECTIONS:
            target = page.locator(f"#{anchor}").first
            target.scroll_into_view_if_needed()
            page.wait_for_timeout(550)
            path = OUT / f"{name}.png"
            page.screenshot(path=str(path), full_page=False)
            print(name, path.stat().st_size // 1024, "KB")
        browser.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())