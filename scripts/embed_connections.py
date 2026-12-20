#!/usr/bin/env python3
"""Inject editable regional defaults without putting connection values in Git."""
import argparse
import base64
import binascii
import json
import os
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET

from region_registry import load_registry

ENV = "ITSDESK_CONNECTIONS"
DEFAULT_ANCHOR = "pub static ref DEFAULT_SETTINGS: RwLock<HashMap<String, String>> = Default::default();"
JNI_ANCHOR = '    #[no_mangle]\n    pub unsafe extern "system" fn Java_ffi_FFI_startServer('
JNI_METHOD = '''    // Defaults are passed once by the Android Application before activity or service startup.
    #[no_mangle]
    pub unsafe extern "system" fn Java_ffi_FFI_setRegionalDefaults(
        mut env: JNIEnv,
        _class: JClass,
        server: JString,
        key: JString,
    ) {
        let Ok(server) = env.get_string(&server) else { return; };
        let Ok(key) = env.get_string(&key) else { return; };
        let server: String = server.into();
        let key: String = key.into();
        if server.is_empty() || key.is_empty() {
            return;
        }
        let mut defaults = config::DEFAULT_SETTINGS.write().unwrap();
        defaults.insert("custom-rendezvous-server".to_owned(), server);
        defaults.insert("key".to_owned(), key);
    }

'''

def fail(message):
    raise SystemExit(message)

def connections(registry):
    try:
        data = json.loads(os.environ.get(ENV, ""))
    except (ValueError, TypeError):
        fail("Missing or invalid ITSDESK_CONNECTIONS repository secret")
    codes = {r["code"] for r in registry["regions"]}
    if not isinstance(data, dict) or set(data) != codes | {"key"}:
        fail("Connection secret must contain all registered codes and key")
    for code in codes:
        host = data[code]
        if not isinstance(host, str) or not re.fullmatch(r"[a-zA-Z0-9](?:[a-zA-Z0-9.-]*[a-zA-Z0-9])?", host) or "." not in host:
            fail("Invalid ID server for " + code)
    if len({data[c] for c in codes}) != len(codes):
        fail("Regional ID servers must be distinct")
    try:
        key = data["key"]
        if not isinstance(key, str) or len(base64.b64decode(key, validate=True)) != 32:
            fail("Invalid server public key")
    except (ValueError, TypeError, binascii.Error):
        fail("Invalid server public key")
    if os.environ.get("GITHUB_ACTIONS") == "true":
        for v in data.values():
            print("::add-mask::" + v, flush=True)
    return data

def replace_once(path, anchor, replacement):
    raw = path.read_bytes()
    text = raw.decode("utf-8")
    newline = "\r\n" if b"\r\n" in raw else "\n"
    text = text.replace("\r\n", "\n")
    if text.count(anchor) != 1:
        fail("Unexpected upstream source anchor in " + path.name)
    path.write_bytes(text.replace(anchor, replacement).replace("\n", newline).encode("utf-8"))

def windows(root, data, region):
    path = root / "libs/hbb_common/src/config.rs"
    replacement = (
        "pub static ref DEFAULT_SETTINGS: RwLock<HashMap<String, String>> = {\n"
        "        let mut defaults = HashMap::new();\n"
        f'        defaults.insert("custom-rendezvous-server".to_owned(), {json.dumps(data[region])}.to_owned());\n'
        f'        defaults.insert("key".to_owned(), {json.dumps(data["key"])}.to_owned());\n'
        "        RwLock::new(defaults)\n"
        "    };"
    )
    replace_once(path, DEFAULT_ANCHOR, replacement)

def android_native(root):
    replace_once(root / "src/flutter_ffi.rs", JNI_ANCHOR, JNI_METHOD + JNI_ANCHOR)

def android_package(root, registry, data):
    namespace = registry["androidNamespace"]
    app = root / "flutter/android/app/src"
    kotlin = app / "main/kotlin"
    replace_once(kotlin / "ffi.kt", "    external fun onAppStart(ctx: Context)",
                 "    external fun setRegionalDefaults(server: String, key: String)\n    external fun onAppStart(ctx: Context)")
    replace_once(kotlin / Path(namespace.replace(".", "/")) / "MainApplication.kt",
                 "        FFI.onAppStart(applicationContext)",
                 "        FFI.setRegionalDefaults(getString(R.string.itsdesk_id_server), getString(R.string.itsdesk_server_key))\n        FFI.onAppStart(applicationContext)")
    for r in registry["regions"]:
        folder = app / r["android"]["flavor"] / "res/values"
        folder.mkdir(parents=True, exist_ok=True)
        resources = ET.Element("resources")
        for name, value in (("itsdesk_id_server", data[r["code"]]), ("itsdesk_server_key", data["key"])):
            node = ET.SubElement(resources, "string", name=name, translatable="false")
            node.text = value
        ET.ElementTree(resources).write(folder / "itsdesk_connection.xml", encoding="utf-8", xml_declaration=True)

def verify_windows(binary, data, region):
    content = binary.read_bytes()
    if any(v.encode("ascii") not in content for v in (data[region], data["key"])):
        fail("Missing regional defaults in Windows DLL")
    if any(v.encode("ascii") in content for code, v in data.items() if code not in (region, "key")):
        fail("Wrong regional defaults in Windows DLL")

def verify_android(apk, aapt, data, region):
    try:
        output = subprocess.check_output([str(aapt), "dump", "--values", "resources", str(apk)], stderr=subprocess.DEVNULL).decode("utf-8", errors="replace")
    except (OSError, subprocess.CalledProcessError):
        fail("Could not inspect APK resources")
    for resource, value in (("itsdesk_id_server", data[region]), ("itsdesk_server_key", data["key"])):
        rows = output.splitlines()
        if not any(resource in line and value in "\n".join(rows[i:i+5]) for i, line in enumerate(rows)):
            fail("Missing or incorrect packaged resource: " + resource)
    if any(v in output for code, v in data.items() if code not in (region, "key")):
        fail("Wrong regional server in APK")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("validate", "windows", "android-native", "android-package", "verify-windows", "verify-android"))
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--registry", type=Path, default=Path(__file__).resolve().parents[1] / "regions.json")
    parser.add_argument("--region")
    parser.add_argument("--binary", type=Path)
    parser.add_argument("--aapt", type=Path)
    args = parser.parse_args()
    registry = load_registry(args.registry)
    if args.mode == "android-native":
        android_native(args.root)
    else:
        data = connections(registry)
        if args.mode in ("windows", "verify-windows", "verify-android") and args.region not in {r["code"] for r in registry["regions"]}:
            fail("Invalid region selection")
        if args.mode == "windows":
            windows(args.root, data, args.region)
        elif args.mode == "android-package":
            android_package(args.root, registry, data)
        elif args.mode == "verify-windows":
            verify_windows(args.binary, data, args.region)
        elif args.mode == "verify-android":
            verify_android(args.binary, args.aapt, data, args.region)
    print("PASS: " + args.mode + " regional connection configuration")


if __name__ == "__main__":
    main()
