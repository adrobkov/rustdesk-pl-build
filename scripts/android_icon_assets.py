#!/usr/bin/env python3
"""Stage and verify the regional Flutter artwork for each Android flavor."""
import argparse
from pathlib import Path
from zipfile import ZipFile

from brand_windows import icon_assets
from region_registry import load_registry

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("prepare", "verify"))
    parser.add_argument("--region", required=True)
    parser.add_argument("--apk", type=Path)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    args = parser.parse_args()
    registry = load_registry(Path(__file__).resolve().parents[1] / "regions.json")
    region = next((r for r in registry["regions"] if r["code"] == args.region), None)
    if region is None:
        parser.error("Unknown region")
    for path, data in icon_assets(region["code"], region["iconRgb"]).items():
        if not path.startswith("flutter/assets/"):
            continue
        if args.mode == "prepare":
            (args.root / path).write_bytes(data)
        else:
            if args.apk is None:
                parser.error("--apk is required")
            apk_path = "assets/flutter_assets/" + path.removeprefix("flutter/")
            with ZipFile(args.apk) as archive:
                if archive.read(apk_path) != data:
                    raise SystemExit("Incorrect packaged Flutter icon: " + apk_path)
    print("PASS: " + args.mode + " Flutter regional icon " + args.region)

if __name__ == "__main__":
    main()
