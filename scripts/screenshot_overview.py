#!/usr/bin/env python3
"""Full-page (long) screenshot of overview.html using local Chrome/Edge headless.

Usage:
    python screenshot_overview.py <overview.html> [-o overview.png] [--width 1440] [--scale 2]

No Python dependencies. Requires a local Chrome/Chromium/Edge (set CHROME_PATH
to override auto-detection). Height is read from the page title (the overview
HTML built by build_overview.py sets `PL_HEIGHT=<scrollHeight>` on load).
"""
from __future__ import annotations

import argparse
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile


def find_browser():
    env = os.environ.get("CHROME_PATH")
    cands = []
    if env:
        cands.append(env)
    if sys.platform.startswith("win"):
        bases = [
            os.environ.get("PROGRAMFILES", r"C:\Program Files"),
            os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)"),
            os.environ.get("LOCALAPPDATA", ""),
        ]
        for base in bases:
            if not base:
                continue
            cands += [
                os.path.join(base, "Google", "Chrome", "Application", "chrome.exe"),
                os.path.join(base, "Microsoft", "Edge", "Application", "msedge.exe"),
            ]
    elif sys.platform == "darwin":
        cands += [
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
            "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
            "/Applications/Chromium.app/Contents/MacOS/Chromium",
        ]
    else:
        for name in (
            "google-chrome", "google-chrome-stable", "chromium", "chromium-browser",
            "microsoft-edge", "microsoft-edge-stable",
        ):
            p = shutil.which(name)
            if p:
                cands.append(p)
    for c in cands:
        if c and os.path.isfile(c):
            return c
    return None


def run(cmd, timeout=120):
    return subprocess.run(
        cmd, capture_output=True, text=True, errors="ignore", timeout=timeout
    )


def get_height(browser, url, width, profile):
    cmd = [
        browser, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-sandbox",
        f"--user-data-dir={profile}", f"--window-size={width},1000",
        "--virtual-time-budget=3000", "--dump-dom", url,
    ]
    try:
        out = run(cmd)
    except Exception as exc:  # noqa: BLE001
        print(f"height probe failed: {exc}", file=sys.stderr)
        return None
    m = re.search(r"PL_HEIGHT=(\d+)", out.stdout or "")
    return int(m.group(1)) if m else None


def take_screenshot(browser, url, width, height, scale, out_png, profile):
    cmd = [
        browser, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-sandbox",
        f"--user-data-dir={profile}", f"--window-size={width},{height}",
        f"--force-device-scale-factor={scale}",
        f"--screenshot={out_png}", url,
    ]
    try:
        run(cmd)
    except Exception as exc:  # noqa: BLE001
        print(f"screenshot failed: {exc}", file=sys.stderr)
        return False
    return os.path.isfile(out_png) and os.path.getsize(out_png) > 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Long screenshot of overview.html")
    parser.add_argument("html", help="path to overview.html")
    parser.add_argument("-o", "--output", help="output png (default: overview.png next to html)")
    parser.add_argument("--width", type=int, default=1440)
    parser.add_argument("--scale", type=int, default=2, help="device scale factor (default 2)")
    args = parser.parse_args()

    html_path = os.path.abspath(args.html)
    if not os.path.isfile(html_path):
        print(f"error: {html_path} not found", file=sys.stderr)
        return 2

    browser = find_browser()
    if not browser:
        print("error: Chrome/Chromium/Edge not found; set CHROME_PATH", file=sys.stderr)
        return 3

    out_png = os.path.abspath(args.output) if args.output else os.path.join(
        os.path.dirname(html_path), "overview.png"
    )
    url = pathlib.Path(html_path).resolve().as_uri()

    with tempfile.TemporaryDirectory(prefix="pl_shot_") as tmp:
        profile1 = os.path.join(tmp, "profile1")
        height = get_height(browser, url, args.width, profile1)
        if not height:
            height = 6000
            print("warning: height probe failed; falling back to 6000px", file=sys.stderr)
        height = max(600, min(height + 24, 30000))
        profile2 = os.path.join(tmp, "profile2")
        ok = take_screenshot(browser, url, args.width, height, args.scale, out_png, profile2)

    if not ok:
        print("error: screenshot was not created", file=sys.stderr)
        return 1

    size_kb = os.path.getsize(out_png) // 1024
    print(f"screenshot {args.width}x{height} @{args.scale}x -> {out_png} ({size_kb} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
