#!/usr/bin/env python3
"""POC browser check: age bucket chips and result count against the fixture server.

Expected for the 7 Days window with the fixture channel:
  0-24h = 2, 24-48h = 1, 48-72h = 1, 3-7d = 1, undated = 1, future = 1, cards = 7.
Writes a screenshot to docs/report/screenshots/06-age-chips-fixture.png.
Run the fixture server first: python scripts/poc/fixture_server.py --port 8011
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path

from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parent.parent.parent
SHOT = ROOT / "docs" / "report" / "screenshots" / "06-age-chips-fixture.png"
URL = os.environ.get("TWEETXFIND_URL", "http://127.0.0.1:8011/")
CHROME = os.environ.get("CHROME_PATH", "/tmp/chromium")
EXPECTED = {"0-24h": "2", "24-48h": "1", "48-72h": "1", "3-7d": "1", "undated": "1", "future": "1"}


async def main() -> int:
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            executable_path=CHROME, headless=True,
            args=["--no-sandbox", "--disable-gpu", "--no-zygote"],
        )
        page = await browser.new_page(viewport={"width": 1440, "height": 900})
        await page.goto(URL)
        await page.wait_for_selector(".window-pill")
        await page.get_by_text("7 Days", exact=True).click()
        await page.fill(".search-input", "fixture")
        await page.click("button.go")
        await page.wait_for_selector(".card", timeout=20000)
        await page.wait_for_timeout(800)
        chips = {}
        for chip in await page.locator(".stat.bucket").all():
            parts = (await chip.inner_text()).split()
            chips[parts[0]] = parts[1]
        cards = await page.locator(".card").count()
        await page.screenshot(path=str(SHOT), full_page=False)
        await browser.close()
    result = {"cards": cards, "chips": chips, "expected": EXPECTED}
    print(json.dumps(result, indent=2))
    ok = cards == 7 and chips == EXPECTED
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
