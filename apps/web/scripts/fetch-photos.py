#!/usr/bin/env python3
"""Fetch CC0 cover and dish photos into public/images.

    python scripts/fetch-photos.py [--force]

Photos come from Openverse, restricted to CC0 and public domain, so the app can
ship them without attribution obligations. Provenance is still recorded in
public/images/CREDITS.md, because knowing where an asset came from is cheaper
than rediscovering it. Requires network access and macOS `sips` for resizing.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from pathlib import Path

IMAGES = Path(__file__).resolve().parent.parent / "public" / "images"
CREDITS = IMAGES / "CREDITS.md"
API = "https://api.openverse.org/v1/images/"

# (output file, search query, needs landscape orientation)
TARGETS: list[tuple[str, str, bool]] = [
    ("konkani-spice-cover.jpg", "prawns curry", True),
    ("green-leaf-kitchen-cover.jpg", "indian thali", True),
    ("punjabi-tadka-cover.jpg", "naan curry indian", True),
    ("biryani-adda-cover.jpg", "biryani", True),
    ("the-morning-fork-cover.jpg", "breakfast pancakes coffee cafe table", True),
    ("dish-koliwada-prawns.jpg", "fried prawns", False),
    ("dish-malvani-chicken-curry.jpg", "indian chicken curry bowl coconut", False),
    ("dish-masala-dosa.jpg", "masala dosa south indian", False),
    ("dish-millet-thali.jpg", "thali", False),
    ("dish-paneer-tikka.jpg", "paneer tikka skewers", False),
    ("dish-butter-chicken.jpg", "butter chicken curry", False),
    ("dish-hyderabadi-biryani.jpg", "chicken biryani", False),
    ("dish-mutton-biryani.jpg", "mutton biryani rice", False),
]


def search(query: str, landscape: bool) -> dict | None:
    params = urllib.parse.urlencode(
        {
            "q": query,
            "license": "cc0,pdm",
            "page_size": "20",
            "mature": "false",
        }
    )
    request = urllib.request.Request(
        f"{API}?{params}",
        headers={"User-Agent": "fooddelivery-dev/0.1 (local asset fetch)"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.load(response)

    best: dict | None = None
    best_score = -1.0
    for result in payload.get("results", []):
        width = result.get("width") or 0
        height = result.get("height") or 0
        if width < 800 or height < 600:
            continue
        ratio = width / height if height else 0
        if ratio < 0.6 or ratio > 2.4:
            continue
        # Cards crop with object-cover, so landscape is a preference, not a rule.
        target_ratio = 1.5 if landscape else 1.0
        score = -abs(ratio - target_ratio) + width / 20000
        if score > best_score:
            best_score = score
            best = result
    return best


def download(url: str, destination: Path) -> None:
    request = urllib.request.Request(
        url, headers={"User-Agent": "fooddelivery-dev/0.1 (local asset fetch)"}
    )
    with urllib.request.urlopen(request, timeout=60) as response, tempfile.NamedTemporaryFile(
        suffix=".img", delete=False
    ) as handle:
        handle.write(response.read())
        raw = Path(handle.name)

    try:
        subprocess.run(  # noqa: S603 - fixed binary, no shell
            [
                "sips",
                "-s",
                "format",
                "jpeg",
                "-s",
                "formatOptions",
                "78",
                "-Z",
                "1200",
                str(raw),
                "--out",
                str(destination),
            ],
            check=True,
            capture_output=True,
        )
    finally:
        raw.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true", help="refetch files that already exist")
    parser.add_argument("--only", action="append", default=[], help="only these output filenames")
    parser.add_argument("--query", default=None, help="search terms to use instead, with --only")
    args = parser.parse_args()

    IMAGES.mkdir(parents=True, exist_ok=True)
    credits: list[tuple[str, dict]] = []
    failures: list[str] = []

    targets = [row for row in TARGETS if not args.only or row[0] in args.only]
    for filename, query, landscape in targets:
        target = IMAGES / filename
        if args.query:
            query = args.query
        if target.exists() and not (args.force or args.only):
            print(f"skip   {filename}")
            continue
        try:
            result = search(query, landscape)
            if result is None:
                failures.append(filename)
                print(f"miss   {filename}  ({query})")
                continue
            download(result["url"], target)
            credits.append((filename, result))
            size_kb = target.stat().st_size // 1024
            print(f"ok     {filename}  {size_kb} KB  {result['license'].upper()}")
        except Exception as exc:  # noqa: BLE001 - one bad asset must not stop the rest
            failures.append(filename)
            print(f"fail   {filename}  {type(exc).__name__}: {exc}")
        time.sleep(4.0)

    if credits:
        existing = CREDITS.read_text() if CREDITS.exists() else "# Image credits\n"
        lines = [existing.rstrip(), ""]
        for filename, result in credits:
            creator = result.get("creator") or "unknown"
            lines.append(
                f"- `{filename}` — {result.get('title', 'untitled')} by {creator}, "
                f"{result.get('license', '').upper()} — {result.get('foreign_landing_url') or result.get('url')}"
            )
        CREDITS.write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"\n{len(credits)} downloaded, {len(failures)} missing.")
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
