"""Reproduce the seven screenshot checks without contacting the original site."""

import argparse
import json
import shutil
import time
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageChops
from playwright.sync_api import sync_playwright

from replay import serve

PAGES = {
    "home": "index.html",
    "about.shtml": "about.html",
    "aimania.shtml": "aimania.html",
    "disco.shtml": "disco.html",
    "fc_index.shtml": "fc/index.html",
    "i_index.htm": "i/index.htm",
    "l230909.htm": "l230909.htm",
}


def compare(site, refs, output):
    results = {}
    output.mkdir(exist_ok=True, parents=True)
    with serve(site) as base, sync_playwright() as p:
        b = p.chromium.launch(executable_path=shutil.which("chromium"))
        ctx = b.new_context(
            locale="ja-JP",
            timezone_id="Asia/Tokyo",
            viewport={"width": 1280, "height": 960},
            service_workers="block",
        )
        page = ctx.new_page()
        leaked = []

        def local_only(route):
            if route.request.url.startswith(base):
                route.continue_()
            else:
                leaked.append(route.request.url)
                route.abort()

        ctx.route("**/*", local_only)
        for name, file in PAGES.items():
            page.goto(base + file)
            page.wait_for_timeout(650)
            png = page.screenshot(animations="disabled")
            ref = Image.open(refs / (name + ".png")).convert("RGB")
            actual = Image.open(BytesIO(png)).convert("RGB")
            # AIMANIA contains two copies of the 21-frame up.gif. Compare
            # complete frames for one cycle, never mask the animated area.
            deadline = time.monotonic() + (4 if name == "aimania.shtml" else 0)
            diff = ImageChops.difference(ref, actual)
            while diff.getbbox() and time.monotonic() < deadline:
                png = page.screenshot(animations="disabled")
                actual = Image.open(BytesIO(png)).convert("RGB")
                diff = ImageChops.difference(ref, actual)
            changes = sum(pixel != (0, 0, 0) for pixel in diff.get_flattened_data())
            print(file, diff.getbbox(), changes, flush=True)
            results[file] = {"bounds": diff.getbbox(), "different_pixels": changes}
            (output / (name + ".png")).write_bytes(png)
        b.close()
    if leaked:
        raise RuntimeError(f"Unexpected remote requests: {leaked}")
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site", type=Path)
    parser.add_argument("refs", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    results = compare(args.site, args.refs, args.output)
    (args.output / "comparison.json").write_text(json.dumps(results, indent=2))
    raise SystemExit(int(any(row["bounds"] for row in results.values())))
