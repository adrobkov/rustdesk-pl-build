#!/usr/bin/env python3
"""Windows runtime verification of compiled regional connection defaults.

The MSVC optimizer can split string literals, so a raw byte search is not a
reliable check. Call a read-only native probe instead; do not print the values.
"""
import argparse
import ctypes
import os
from pathlib import Path

from embed_connections import connections, load_registry

PROBE = r'''
// Read-only build verification for the regional defaults. No network or settings changes.
#[cfg(windows)]
#[no_mangle]
pub unsafe extern "C" fn itsdesk_verify_connection_defaults(
    expected_server: *const std::os::raw::c_char,
    expected_key: *const std::os::raw::c_char,
) -> u32 {
    use hbb_common::config::{Config, RENDEZVOUS_PORT};
    if expected_server.is_null() || expected_key.is_null() {
        return 8;
    }
    let Ok(server) = std::ffi::CStr::from_ptr(expected_server).to_str() else { return 8; };
    let Ok(key) = std::ffi::CStr::from_ptr(expected_key).to_str() else { return 8; };
    let mut failures = 0;
    if Config::get_option("custom-rendezvous-server") != server {
        failures |= 1;
    }
    if Config::get_option("key") != key {
        failures |= 2;
    }
    if Config::get_rendezvous_server() != format!("{server}:{RENDEZVOUS_PORT}") {
        failures |= 4;
    }
    failures
}
'''

def prepare(root):
    path = root / "src/lib.rs"
    source = path.read_text(encoding="utf-8")
    if "itsdesk_verify_connection_defaults" in source:
        raise SystemExit("Windows verification probe already present")
    path.write_text(source + "\n" + PROBE, encoding="utf-8")

def verify(binary, data, region):
    path = binary.resolve(strict=True)
    with os.add_dll_directory(str(path.parent)):
        dll = ctypes.CDLL(str(path))
        probe = dll.itsdesk_verify_connection_defaults
        probe.argtypes = [ctypes.c_char_p, ctypes.c_char_p]
        probe.restype = ctypes.c_uint32
        result = probe(data[region].encode("ascii"), data["key"].encode("ascii"))
        if result:
            raise SystemExit("Regional runtime configuration mismatch (bitmask: " + str(result) + ")")
        # A foreign region must be rejected even though it has the same key.
        for code, server in data.items():
            if code not in (region, "key") and not probe(server.encode("ascii"), data["key"].encode("ascii")) & 1:
                raise SystemExit("Foreign regional server unexpectedly accepted")
    print("PASS: effective native ID server and public key for " + region)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=("prepare", "verify"))
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--region")
    parser.add_argument("--binary", type=Path)
    args = parser.parse_args()
    if args.mode == "prepare":
        prepare(args.root)
    else:
        registry = load_registry(Path(__file__).resolve().parents[1] / "regions.json")
        data = connections(registry)
        if args.region not in {r["code"] for r in registry["regions"]} or args.binary is None:
            parser.error("verify requires a registered region and DLL path")
        verify(args.binary, data, args.region)

if __name__ == "__main__":
    main()
