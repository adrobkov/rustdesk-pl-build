#!/usr/bin/env python3
"""Prepare an upstream RustDesk Android checkout for independent regional packages."""
import argparse
import json
from pathlib import Path
import shutil
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from region_registry import load_registry

OLD_PACKAGE = "com.carriez.flutter_hbb"


def fail(message):
    raise SystemExit(message)


def replace_once(text, old, new, label):
    count = text.count(old)
    if count != 1:
        fail(f"{label}: expected exactly one occurrence of {old!r}, found {count}")
    return text.replace(old, new)


def edit_file(path, replacements):
    raw = path.read_bytes()
    text = raw.decode("utf-8")
    newline = "\r\n" if b"\r\n" in raw else "\n"
    normalized = text.replace("\r\n", "\n")
    for old, new in replacements:
        normalized = replace_once(normalized, old, new, str(path))
    path.write_bytes(normalized.replace("\n", newline).encode("utf-8"))


def prepare(root, registry_path, test_signing):
    root = root.resolve()
    registry = load_registry(registry_path)
    namespace = registry["androidNamespace"]
    kotlin_root = root / "flutter/android/app/src/main/kotlin"
    old_dir = kotlin_root / "com/carriez/flutter_hbb"
    new_dir = kotlin_root / Path(namespace.replace(".", "/"))
    if not old_dir.is_dir():
        fail(f"Expected upstream Kotlin package directory is missing: {old_dir}")
    if new_dir.exists():
        fail(f"Target Kotlin package already exists: {new_dir}")
    new_dir.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(old_dir), str(new_dir))
    for parent in (kotlin_root / "com/carriez", kotlin_root / "com"):
        try:
            parent.rmdir()
        except OSError:
            pass

    for path in new_dir.rglob("*.kt"):
        raw = path.read_bytes()
        text = raw.decode("utf-8")
        # Some upstream Kotlin sources intentionally live in the independent
        # package "hbb"; only app classes/imports using the old app namespace
        # are relocated. Do not force every file into the app namespace.
        if OLD_PACKAGE in text:
            path.write_bytes(text.replace(OLD_PACKAGE, namespace).encode("utf-8"))

    ffi_path = kotlin_root / "ffi.kt"
    ffi_text = ffi_path.read_text(encoding="utf-8")
    if "package ffi" not in ffi_text:
        fail("JNI bridge package ffi must remain unchanged")
    if f"import {namespace}.RdClipboardManager" not in ffi_text:
        ffi_text = replace_once(
            ffi_text,
            f"import {OLD_PACKAGE}.RdClipboardManager",
            f"import {namespace}.RdClipboardManager",
            str(ffi_path),
        )
        ffi_path.write_text(ffi_text, encoding="utf-8")

    boot = new_dir / "BootReceiver.kt"
    boot_text = boot.read_text(encoding="utf-8")
    boot_text = replace_once(
        boot_text,
        f'const val DEBUG_BOOT_COMPLETED = "{namespace}.DEBUG_BOOT_COMPLETED"\n\n',
        "",
        str(boot),
    )
    boot_text = replace_once(
        boot_text,
        "Intent.ACTION_BOOT_COMPLETED == intent.action || DEBUG_BOOT_COMPLETED == intent.action",
        'Intent.ACTION_BOOT_COMPLETED == intent.action || "' + "$" + '{context.packageName}.DEBUG_BOOT_COMPLETED" == intent.action',
        str(boot),
    )
    boot_text = replace_once(boot_text, 'Toast.makeText(context, "RustDesk is Open", Toast.LENGTH_LONG).show()', 'Toast.makeText(context, context.getString(R.string.app_name) + " is Open", Toast.LENGTH_LONG).show()', str(boot))
    boot.write_text(boot_text, encoding="utf-8")

    # Use the flavor-specific application label for Android foreground-service
    # notifications and the visible notification channel name.
    main_service = new_dir / "MainService.kt"
    service_text = main_service.read_text(encoding="utf-8")
    service_text = replace_once(
        service_text,
        'const val DEFAULT_NOTIFY_TITLE = "RustDesk"\n',
        "",
        str(main_service),
    )
    service_text = replace_once(
        service_text,
        'val channelName = "RustDesk Service"',
        'val channelName = getString(R.string.app_name) + " Service"',
        str(main_service),
    )
    service_text = replace_once(
        service_text,
        'description = "RustDesk Service Channel"',
        'description = getString(R.string.app_name) + " Service Channel"',
        str(main_service),
    )
    service_text = replace_once(
        service_text,
        ".setContentTitle(DEFAULT_NOTIFY_TITLE)",
        ".setContentTitle(getString(R.string.app_name))",
        str(main_service),
    )
    service_text = replace_once(
        service_text,
        "val title = _title ?: DEFAULT_NOTIFY_TITLE",
        "val title = _title ?: getString(R.string.app_name)",
        str(main_service),
    )
    if "DEFAULT_NOTIFY_TITLE" in service_text:
        fail("Unpatched notification title reference")
    main_service.write_text(service_text, encoding="utf-8")

    main_manifest = root / "flutter/android/app/src/main/AndroidManifest.xml"
    edit_file(main_manifest, [
        (f'package="{OLD_PACKAGE}"', f'package="{namespace}"'),
        ('android:label="RustDesk"', 'android:label="@string/app_name"'),
        ('android:label="RustDesk Input"', 'android:label="@string/input_service_name"'),
        (f'android:name="{OLD_PACKAGE}.DEBUG_BOOT_COMPLETED"', 'android:name="' + "$" + '{debugBootAction}"'),
    ])
    for rel in ("flutter/android/app/src/debug/AndroidManifest.xml", "flutter/android/app/src/profile/AndroidManifest.xml"):
        edit_file(root / rel, [(f'package="{OLD_PACKAGE}"', f'package="{namespace}"')])

    gradle = root / "flutter/android/app/build.gradle"
    text = gradle.read_text(encoding="utf-8")
    if "regionalRegistry" not in text:
        text = replace_once(
            text,
            "}\n\ndef keystoreProperties = new Properties()",
            "}\n\ndef regionalRegistryFile = rootProject.file('../../regions.json')\n"
            "if (!regionalRegistryFile.isFile()) throw new GradleException('Missing regions.json')\n"
            "def regionalRegistry = new JsonSlurper().parse(regionalRegistryFile)\n\n"
            "def keystoreProperties = new Properties()",
            str(gradle),
        )
    text = replace_once(text, f'namespace "{OLD_PACKAGE}"', "namespace regionalRegistry.androidNamespace", str(gradle))
    text = replace_once(text, f'applicationId "{OLD_PACKAGE}"', "applicationId regionalRegistry.androidNamespace", str(gradle))
    flavor_block = (
        '    flavorDimensions "region"\n'
        '    productFlavors {\n'
        '        regionalRegistry.regions.each { region ->\n'
        '            create(region.android.flavor) {\n'
        '                dimension "region"\n'
        '                applicationId region.android.applicationId\n'
        '                resValue "string", "app_name", region.appName\n'
        '                resValue "string", "input_service_name", "${region.appName} Input"\n'
        '                manifestPlaceholders = [\n'
        '                    debugBootAction: "' + "$" + '{region.android.applicationId}.DEBUG_BOOT_COMPLETED"\n'
        '                ]\n'
        '            }\n'
        '        }\n'
        '    }\n\n'
    )
    if 'flavorDimensions "region"' not in text:
        text = replace_once(text, "    signingConfigs {\n", flavor_block + "    signingConfigs {\n", str(gradle))
    if test_signing:
        text = replace_once(text, "signingConfig signingConfigs.release", "signingConfig signingConfigs.debug", str(gradle))
    gradle.write_text(text, encoding="utf-8")

    leftovers = []
    for path in (root / "flutter/android").rglob("*"):
        if path.is_file() and path.suffix in (".kt", ".xml", ".gradle"):
            try:
                content = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            if OLD_PACKAGE in content:
                leftovers.append(str(path.relative_to(root)))
    if leftovers:
        fail("Old Android package references remain: " + ", ".join(leftovers))

    kt_files = list((root / "flutter/android/app/src/main/kotlin").rglob("*.kt"))
    external_files = [str(path.relative_to(root)) for path in kt_files if "external fun" in path.read_text(encoding="utf-8")]
    if external_files != ["flutter/android/app/src/main/kotlin/ffi.kt"]:
        fail("All Android external fun declarations must remain in ffi.kt: " + ", ".join(external_files))
    if "package ffi" not in ffi_path.read_text(encoding="utf-8"):
        fail("JNI bridge package ffi was changed")

    # Use the same deterministic artwork as Windows, per Gradle flavor.
    from brand_windows import render, png
    app_src = root / "flutter/android/app/src"
    for region in registry["regions"]:
        res = app_src / region["android"]["flavor"] / "res"
        for density, size in (("mdpi",48),("hdpi",72),("xhdpi",96),("xxhdpi",144),("xxxhdpi",192)):
            folder = res / ("mipmap-" + density)
            folder.mkdir(parents=True, exist_ok=True)
            data = png(size, render(region["code"], size, region["iconRgb"]))
            for name in ("ic_launcher.png", "ic_launcher_round.png"):
                (folder / name).write_bytes(data)
    # Remove upstream adaptive icon XML so it cannot override regional PNGs.
    for name in ("ic_launcher.xml", "ic_launcher_round.xml"):
        for path in (app_src / "main/res").glob("mipmap-anydpi*/" + name):
            path.unlink()

    result = {
        "namespace": namespace,
        "regions": [
            {
                "code": region["code"],
                "appName": region["appName"],
                "flavor": region["android"]["flavor"],
                "applicationId": region["android"]["applicationId"],
            }
            for region in registry["regions"]
        ],
        "kotlin_package_relocated": True,
        "ffi_package_preserved": True,
        "test_debug_signing": test_signing,
        "icon": "itsDesk regional letters and flag colors (variant C)",
    }
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--registry", type=Path, required=True)
    parser.add_argument("--test-signing", action="store_true")
    args = parser.parse_args()
    result = prepare(args.root, args.registry, args.test_signing)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
