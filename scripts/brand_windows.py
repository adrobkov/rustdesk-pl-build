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

GLYPHS = {
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "B": ("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    "C": ("01111", "10000", "10000", "10000", "10000", "10000", "01111"),
    "D": ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "F": ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    "G": ("01111", "10000", "10000", "10111", "10001", "10001", "01110"),
    "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    "I": ("11111", "00100", "00100", "00100", "00100", "00100", "11111"),
    "J": ("00111", "00010", "00010", "00010", "10010", "10010", "01100"),
    "K": ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    "M": ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "P": ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    "Q": ("01110", "10001", "10001", "10001", "10101", "10010", "01101"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    "V": ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    "W": ("10001", "10001", "10001", "10101", "10101", "10101", "01010"),
    "X": ("10001", "10001", "01010", "00100", "01010", "10001", "10001"),
    "Y": ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    "Z": ("11111", "00001", "00010", "00100", "01000", "10000", "11111"),
}
SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)


def fail(message):
    raise SystemExit(message)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def render(region, size, color):
    """Shared monitor/iD/region badge, with simplified small tray frames."""
    import math
    navy = (12, 39, 72)
    white = (255, 255, 255)
    def rounded(x, y, l, t, r, b, rad):
        if not (l <= x <= r and t <= y <= b):
            return False
        dx = max(l + rad - x, 0, x - r + rad)
        dy = max(t + rad - y, 0, y - b + rad)
        return dx*dx + dy*dy <= rad*rad
    def letters(x, y, l, t, scale):
        ix, iy = int((x-l)/scale), int((y-t)/scale)
        if x < l or y < t or not 0 <= iy < 7:
            return False
        for offset, ch in zip((0, 6), region):
            if 0 <= ix-offset < 5 and GLYPHS[ch][iy][ix-offset] == "1":
                return True
        return False
    def pixel(x, y):
        if not rounded(x,y,0.5,0.5,31.5,31.5,6):
            return (0,0,0,0)
        if size <= 24:
            if rounded(x,y,2,2,30,30,5):
                rgb = white if letters(x,y,5,9,2) else color
                return (*rgb,255)
            return (*white,255)
        rgb = white
        # Monitor frame and stand.
        if rounded(x,y,5,10,28,25,3) and not rounded(x,y,6.3,11.3,26.7,23.7,2):
            rgb = navy
        if (14 <= x <= 16 and 24 <= y <= 27) or rounded(x,y,10,26,20,27.7,0.7):
            rgb = navy
        # iD monogram.
        if (10 <= x <= 12.5 and 15 <= y <= 21) or (x-11.25)**2+(y-13.2)**2 <= 1.25**2:
            rgb = navy
        if rounded(x,y,14,12.5,22,21.5,3.8) and not rounded(x,y,16.7,15,19.5,19,1.4):
            rgb = navy
        # Regional curved accent.
        theta = math.atan2(y-18,x-16)
        radius = math.hypot(x-16,y-18)
        if 12.5 <= radius <= 14.5 and -2.95 <= theta <= -0.75:
            rgb = color
        if rounded(x,y,18,21,29,28,2.4):
            rgb = white if letters(x,y,19.1,21.7,0.78) else color
        return (*rgb,255)
    out = bytearray()
    ss = 4
    for py in range(size):
        for px in range(size):
            samples = [pixel((px+(sx+.5)/ss)*32/size,(py+(sy+.5)/ss)*32/size)
                       for sy in range(ss) for sx in range(ss)]
            a = sum(p[3] for p in samples)
            out.extend(tuple(round(sum(p[i]*p[3] for p in samples)/a) if a else 0 for i in range(3))+(round(a/(ss*ss)),))
    return bytes(out)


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
        if rel.startswith(("res/", "flutter/windows/")) and not path.is_file():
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
