# itsDesk regional clients

Unofficial, independently installable regional RustDesk clients built from pinned upstream source. Windows and Android builds share one extensible region registry: `regions.json`.

## Registered variants

| Region | Application | Android application ID | Windows executable |
| --- | --- | --- | --- |
| PL | itsDeskPL | `ru.itsdesk.pl` | `itsDeskPL.exe` |
| EE | itsDeskEE | `ru.itsdesk.ee` | `itsDeskEE.exe` |
| RU | itsDeskRU | `ru.itsdesk.ru` | `itsDeskRU.exe` |

Add future regions to `regions.json` and approved RGBA icon frames/palette to `scripts/regional_icon_data.py`; workflows, Gradle flavors and variant selection are derived from that registry. Region codes use uppercase ISO 3166-1 alpha-2.

## Windows x64

Workflow: **Build itsDesk regional clients (Windows x64)**.

- Current pilot source: upstream RustDesk 1.5.5, pinned commit `c8fcee54fa301850cbe22190e0c2dc38ba4f67bf`.
- Choose `ALL` or comma-separated region codes in workflow dispatch.
- Each artifact contains the complete portable distribution directory, DLLs, `data`, upstream license, provenance and SHA-256 sums.
- The existing historical RustDeskPL 1.5.0 workflow remains available.

Windows and Android share variant C: large regional letters on a saturated background with the colors of the region's flag at the bottom. Windows tray uses dedicated embedded 16–64px PNGs from the same artwork selected by the system small-icon metric; Windows executable and Flutter icons share the design.

## Android

Workflow: **Build itsDesk regional clients (Android)**.

- Upstream RustDesk 1.5.5, pinned commit `c8fcee54fa301850cbe22190e0c2dc38ba4f67bf`.
- Android package namespace: `ru.itsdesk`; each registered region has a unique application ID so all regional apps can be installed simultaneously with separate app data.
- The build relocates upstream Kotlin app classes to the custom namespace. The JNI bridge remains in `ffi.FFI`, matching the upstream Android JNI contract.
- The workflow compiles ARM64, ARMv7 and x86_64 native libraries once, then packages one universal APK per selected region.
- Each regional flavor uses the shared variant C artwork for the launcher and packaged Flutter assets.
- The artifact contains one folder per selected region, each with its APK, build provenance, SHA-256 sums, registry and build instructions.

### Android signing limitation

Pilot APKs are signed with the ephemeral Android debug keystore generated on the hosted runner. All variants from the same run share that certificate, but a later workflow run gets a different key and cannot update an earlier installation in place. Uninstalling first deletes that app's local data. These are test APKs, not production or Play Store releases. Before release/update testing, the owner must provision a persistent signing key and keep its private material outside the repository and build artifacts.

The URI scheme remains the upstream `rustdesk://`; with multiple regional apps installed, Android may show an app chooser for such links.

## Regional connection defaults

Both workflows require the repository Actions secret `ITSDESK_CONNECTIONS`, a JSON object mapping registered region codes to ID server hostnames and `key` to the common base64 Ed25519 **public** server key. The build rejects missing or invalid values. Relay and API settings are left unchanged; RustDesk infers the relay when not explicitly configured. The values are editable defaults, not enforced settings: existing local settings take precedence. Android loads its flavor-specific defaults in the Application startup before activity or foreground service. The secret is not written to Git or plaintext build provenance; built clients necessarily contain their own public connection parameters. Never provide a server private key or APK signing key in this setting.

## Acceptance and safety

Hosted CI checks package identity, app labels, JNI placement, ABI contents, APK signatures, provenance and checksums. Device-level acceptance still needs to verify simultaneous installation, independent IDs/configuration, permissions, accessibility/input service, boot behavior, actual remote sessions and future in-place updates with the final owner-controlled signing key.

A successful CI build is not a production deployment. No APK is published to Google Play and no device is modified automatically.

Source licensing is unchanged. Every artifact identifies the exact upstream commit and builder revision. This is not an official RustDesk release.
