"""Capture Track E product screenshot evidence against a running app.

Example:
    python scripts/capture_product_screenshots.py --base-url http://127.0.0.1:8000

The repository does not currently declare Playwright as a dependency. When it is
not installed, this script writes a manifest that clearly records the blocker.
"""

from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path


SCREENSHOTS = {
    "aircraft_board": "/control/aircraft",
    "rfo_detail_drawer": "/control/aircraft",
    "meeting_console": "/control/meeting",
    "meeting_tv": "/control/meeting?display=tv",
    "lobby": "/lobby",
    "assignment_dropdown": "/floor/assignments",
}


async def _capture(base_url: str, output_dir: Path) -> dict[str, str]:
    from playwright.async_api import async_playwright

    output_dir.mkdir(parents=True, exist_ok=True)
    results = {}
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page(viewport={"width": 1440, "height": 1000})
        for name, path in SCREENSHOTS.items():
            target = f"{base_url.rstrip('/')}{path}"
            await page.goto(target, wait_until="networkidle")
            screenshot_path = output_dir / f"{name}.png"
            await page.screenshot(path=str(screenshot_path), full_page=True)
            results[name] = str(screenshot_path)
        await browser.close()
    return results


async def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--output-dir", default="outputs/screenshots")
    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = output_dir / "capture_manifest.json"
    try:
        files = await _capture(args.base_url, output_dir)
    except ModuleNotFoundError as exc:
        manifest_path.write_text(
            json.dumps(
                {
                    "status": "blocked",
                    "reason": f"Missing optional browser dependency: {exc.name}",
                    "expected_screenshots": [f"{name}.png" for name in SCREENSHOTS],
                    "base_url": args.base_url,
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        print(f"Screenshot capture blocked; wrote {manifest_path}")
        return 2

    manifest_path.write_text(
        json.dumps({"status": "captured", "files": files}, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Captured {len(files)} screenshots in {output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
