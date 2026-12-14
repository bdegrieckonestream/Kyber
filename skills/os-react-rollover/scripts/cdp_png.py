"""Decode the newest Page.captureScreenshot CDP response into a PNG.

The Cursor IDE browser saves large CDP responses as JSON files instead of returning them inline; this writes the
image out of the newest one. Recipe: references/browser-capture.md.

Usage: python cdp_png.py <out.png> [--logs <folder>]
"""
import argparse
import base64
import glob
import json
import os

DEFAULT_LOGS = os.path.expanduser(os.path.join("~", ".cursor", "browser-logs"))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("out")
    parser.add_argument("--logs", default=DEFAULT_LOGS, help="folder of cdp-response-*.json files")
    args = parser.parse_args()
    files = glob.glob(os.path.join(args.logs, "cdp-response-Page.captureScreenshot-*.json"))
    if not files:
        raise SystemExit(f"no Page.captureScreenshot responses in {args.logs}")
    newest = max(files, key=os.path.getmtime)
    with open(newest, encoding="utf-8") as handle:
        payload = json.load(handle)
    data = payload.get("data") or payload.get("result", {}).get("data")
    if not data:
        raise SystemExit(f"{newest} holds no image data")
    with open(args.out, "wb") as out:
        out.write(base64.b64decode(data))
    print(f"{newest} -> {args.out}")


if __name__ == "__main__":
    main()
