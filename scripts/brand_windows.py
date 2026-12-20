#!/usr/bin/env python3
"""Deterministic, dependency-free Windows branding for an upstream RustDesk tree."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
import zlib

from region_registry import load_registry

from regional_icon_data import render

SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)


def fail(message):
    raise SystemExit(message)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def png(size, rgba):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    rows = b"".join(b"\0" + rgba[y * size * 4:(y + 1) * size * 4] for y in range(size))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b"")


def dib(size, rgba):
    xor = bytearray()
    and_mask = bytearray()
    stride = ((size + 31) // 32) * 4
    for y in reversed(range(size)):
        row_mask = bytearray(stride)
        for x in range(size):
            r, g, b, a = rgba[(y * size + x) * 4:(y * size + x + 1) * 4]
            xor.extend((b, g, r, a))
            if a == 0:
                row_mask[x // 8] |= 0x80 >> (x % 8)
        and_mask.extend(row_mask)
    return struct.pack("<IiiHHIIiiII", 40, size, size * 2, 1, 32, 0, len(xor), 0, 0, 0, 0) + xor + and_mask


def ico(frames):
    offset = 6 + 16 * len(frames)
    entries, images = [], []
    for size, rgba in frames:
        data = dib(size, rgba)
        entries.append(struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(data), offset))
        images.append(data)
        offset += len(data)
    return struct.pack("<HHH", 0, 1, len(frames)) + b"".join(entries + images)


def icon_assets(region, color):
    frames = [(size, render(region, size, color)) for size in SIZES]
    all_sizes = ico(frames)
    small = ico([frame for frame in frames if frame[0] <= 64])
    return {
        "res/icon.ico": all_sizes,
        "res/tray-icon.ico": small,
        **{f"res/itsdesk-tray-{size}.png": png(size, rgba) for size, rgba in frames if size <= 64},
        "flutter/windows/runner/resources/app_icon.ico": all_sizes,
        "flutter/assets/icon.ico": all_sizes,
        "flutter/assets/icon.png": png(64, dict(frames)[64]),
    }


def replace_once(text, old, new, path):
    if text.count(old) != 1:
        fail(f"{path}: expected exactly one anchor: {old!r}")
    return text.replace(old, new)


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()


def build_plan(root, region, version, commit, registry_path):
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
        fail("Expected a numeric upstream version (major.minor.patch)")
    if not re.fullmatch(r"[0-9a-f]{40}", commit) or git(root, "rev-parse", "HEAD") != commit:
        fail("Unexpected upstream source commit")
    cargo = (root / "Cargo.toml").read_text(encoding="utf-8")
    package = cargo.split("[package]", 1)[1].split("\n[", 1)[0]
    if not re.search(r'^version\s*=\s*"' + re.escape(version) + r'"\s*$', package, re.M):
        fail("Cargo package version does not match the requested version")
    pubspec = (root / "flutter/pubspec.yaml").read_text(encoding="utf-8")
    if not re.search(r"^version:\s*" + re.escape(version) + r"(?:\+[0-9]+)?\s*$", pubspec, re.M):
        fail("Flutter package version does not match the requested version")
    if not re.search(r"^\s*-\s+assets/\s*$", pubspec, re.M):
        fail("Upstream Flutter assets layout changed")

    registry = load_registry(registry_path)
    region_data = next((item for item in registry["regions"] if item["code"] == region), None)
    if region_data is None:
        fail(f"Region is not registered: {region}")
    app = region_data["appName"]
    color = region_data["iconRgb"]
    aumid = region_data["windows"]["taskbarAppId"]
    edits = {
        "libs/hbb_common/src/config.rs": [
            ('pub static ref APP_NAME: RwLock<String> = RwLock::new("RustDesk".to_owned());',
             f'pub static ref APP_NAME: RwLock<String> = RwLock::new("{app}".to_owned());'),
        ],
        "src/tray.rs": [
            ("        let image = load_icon_from_asset()\n            .unwrap_or(image::load_from_memory(icon).context(\"Failed to open icon path\")?)\n            .into_rgba8();",
             "        #[cfg(target_os = \"windows\")]\n        let image = {\n            use winapi::um::winuser::{GetSystemMetrics, SM_CXSMICON};\n            let size = unsafe { GetSystemMetrics(SM_CXSMICON) };\n            let bytes: &[u8] = match size {\n                ..=16 => include_bytes!(\"../res/itsdesk-tray-16.png\"),\n                ..=20 => include_bytes!(\"../res/itsdesk-tray-20.png\"),\n                ..=24 => include_bytes!(\"../res/itsdesk-tray-24.png\"),\n                ..=32 => include_bytes!(\"../res/itsdesk-tray-32.png\"),\n                ..=40 => include_bytes!(\"../res/itsdesk-tray-40.png\"),\n                ..=48 => include_bytes!(\"../res/itsdesk-tray-48.png\"),\n                _ => include_bytes!(\"../res/itsdesk-tray-64.png\"),\n            };\n            image::load_from_memory(bytes).context(\"Failed to open tray icon\")?.into_rgba8()\n        };\n        #[cfg(not(target_os = \"windows\"))]\n        let image = load_icon_from_asset()\n            .unwrap_or(image::load_from_memory(icon).context(\"Failed to open icon path\")?)\n            .into_rgba8();"),
        ],
        "flutter/windows/runner/Runner.rc": [
            ('VALUE "FileDescription", "RustDesk Remote Desktop"', f'VALUE "FileDescription", "{app} Remote Desktop"'),
            ('VALUE "InternalName", "rustdesk"', f'VALUE "InternalName", "{app}"'),
            ('VALUE "OriginalFilename", "rustdesk.exe"', f'VALUE "OriginalFilename", "{app}.exe"'),
            ('VALUE "ProductName", "RustDesk"', f'VALUE "ProductName", "{app}"'),
        ],
        "flutter/windows/runner/main.cpp": [
            ("#include <windows.h>", '#include <windows.h>\n#include <shobjidl.h>\n#pragma comment(lib, "shell32.lib")'),
            ('  HINSTANCE hInstance = LoadLibraryA("librustdesk.dll");',
             f'  if (FAILED(SetCurrentProcessExplicitAppUserModelID(L"{aumid}"))) {{\n'
             '    std::cerr << "Could not set custom taskbar application ID." << std::endl;\n'
             '  }\n  HINSTANCE hInstance = LoadLibraryA("librustdesk.dll");'),
            ('std::wstring app_name = L"RustDesk";', f'std::wstring app_name = L"{app}";'),
        ],
    }
    plan = {}
    for rel, pairs in edits.items():
        path = root / rel
        if not path.is_file() or path.is_symlink():
            fail(f"Missing or unsafe source file: {rel}")
        raw = path.read_bytes()
        original = raw.decode("utf-8")
        newline = "\r\n" if b"\r\n" in raw else "\n"
        text = original.replace("\r\n", "\n")
        for old, new in pairs:
            text = replace_once(text, old, new, rel)
        plan[rel] = text.replace("\n", newline).encode("utf-8")

    assets = icon_assets(region, color)
    for rel, data in assets.items():
        path = root / rel
        if path.is_symlink() or not path.parent.is_dir():
            fail(f"Missing or unsafe asset location: {rel}")
        if rel.startswith(("res/", "flutter/windows/")) and not rel.startswith("res/itsdesk-tray-") and not path.is_file():
            fail(f"Upstream icon missing: {rel}")
        plan[rel] = data
    manifest = {
        "variant": region,
        "application": app,
        "taskbar_app_id": aumid,
        "icon_rgb": list(color),
        "upstream_version": version,
        "upstream_commit": commit,
        "submodules": git(root, "submodule", "status", "--recursive"),
        "source_edits": {rel: sha256(plan[rel]) for rel in edits},
        "icon_assets": {rel: sha256(data) for rel, data in assets.items()},
    }
    return plan, manifest


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--variant", required=True)
    parser.add_argument("--registry", type=Path, default=Path(__file__).resolve().parents[1] / "regions.json")
    parser.add_argument("--version", required=True)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--check-only", action="store_true")
    args = parser.parse_args()
    root = args.root.resolve()
    plan, manifest = build_plan(root, args.variant, args.version, args.commit, args.registry)
    if not args.check_only:
        for rel, data in plan.items():
            (root / rel).write_bytes(data)
        (root / "VARIANT-BRANDING.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(manifest, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
