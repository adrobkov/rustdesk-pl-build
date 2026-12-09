#!/usr/bin/env python3
"""Validate and select regional RustDesk client definitions."""
import argparse
import json
from pathlib import Path
import re


def fail(message):
    raise SystemExit(message)


ANDROID_ID = re.compile(r"^[a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*)+$")
TASKBAR_ID = re.compile(r"^[A-Za-z0-9_.-]+$")


def load_registry(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        fail(f"Cannot read region registry: {exc}")
    if not isinstance(data, dict) or data.get("schemaVersion") != 1:
        fail("Unsupported region registry schemaVersion")
    namespace = data.get("androidNamespace")
    if not isinstance(namespace, str) or not ANDROID_ID.fullmatch(namespace):
        fail("Invalid androidNamespace")
    regions = data.get("regions")
    if not isinstance(regions, list) or not regions:
        fail("Registry must contain at least one region")
    seen_codes, seen_names, seen_flavors, seen_app_ids, seen_exes, seen_taskbar = (set() for _ in range(6))
    for region in regions:
        if not isinstance(region, dict):
            fail("Every region entry must be an object")
        code = region.get("code")
        if not isinstance(code, str) or not re.fullmatch(r"[A-Z]{2}", code):
            fail(f"Invalid ISO alpha-2 region code: {code!r}")
        app_name = region.get("appName")
        if app_name != f"RustDesk{code}":
            fail(f"{code}: appName must be RustDesk{code}")
        rgb = region.get("iconRgb")
        if not isinstance(rgb, list) or len(rgb) != 3 or any(type(x) is not int or x < 0 or x > 255 for x in rgb):
            fail(f"{code}: iconRgb must contain three integers from 0 to 255")
        windows = region.get("windows")
        android = region.get("android")
        if not isinstance(windows, dict) or not isinstance(android, dict):
            fail(f"{code}: windows and android definitions are required")
        exe = windows.get("executable")
        taskbar = windows.get("taskbarAppId")
        flavor = android.get("flavor")
        app_id = android.get("applicationId")
        if not isinstance(exe, str) or not exe.endswith(".exe") or any(c in exe for c in '\\/:'):
            fail(f"{code}: invalid Windows executable name")
        if not isinstance(taskbar, str) or not TASKBAR_ID.fullmatch(taskbar):
            fail(f"{code}: invalid Windows taskbarAppId")
        if flavor != code.lower():
            fail(f"{code}: Android flavor must be {code.lower()}")
        if not isinstance(app_id, str) or not ANDROID_ID.fullmatch(app_id):
            fail(f"{code}: invalid Android applicationId")
        if not app_id.startswith(namespace + ".") or app_id.rsplit(".", 1)[-1] != code.lower():
            fail(f"{code}: applicationId must be below {namespace} and end in {code.lower()}")
        checks = [
            (seen_codes, code, "region code"),
            (seen_names, app_name, "application name"),
            (seen_flavors, flavor, "Android flavor"),
            (seen_app_ids, app_id, "Android applicationId"),
            (seen_exes, exe.lower(), "Windows executable"),
            (seen_taskbar, taskbar, "Windows taskbarAppId"),
        ]
        for seen, value, label in checks:
            if value in seen:
                fail(f"Duplicate {label}: {value}")
            seen.add(value)
    return data


def select_regions(data, requested):
    all_regions = data["regions"]
    request = requested.strip()
    if not request or request.upper() == "ALL":
        return all_regions
    codes = [item.strip().upper() for item in request.split(",") if item.strip()]
    if not codes:
        fail("No regions selected")
    if len(codes) != len(set(codes)):
        fail("Duplicate region in selection")
    by_code = {item["code"]: item for item in all_regions}
    unknown = [code for code in codes if code not in by_code]
    if unknown:
        fail("Unknown region code(s): " + ", ".join(unknown))
    return [by_code[code] for code in codes]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--registry", type=Path, default=Path(__file__).resolve().parents[1] / "regions.json")
    parser.add_argument("--requested", default="ALL", help="ALL or comma-separated ISO alpha-2 codes")
    parser.add_argument("--format", choices=("json", "codes", "tsv"), default="json")
    args = parser.parse_args()
    data = load_registry(args.registry)
    regions = select_regions(data, args.requested)
    if args.format == "json":
        print(json.dumps(regions, separators=(",", ":"), sort_keys=True))
    elif args.format == "codes":
        print(" ".join(region["code"] for region in regions))
    else:
        for region in regions:
            print("\t".join((region["code"], region["appName"], region["android"]["flavor"], region["android"]["applicationId"])))


if __name__ == "__main__":
    main()
