# RustDesk regional clients

Unofficial, independently installable regional RustDesk clients built from pinned upstream source. Windows and Android builds share one extensible region registry: `regions.json`.

## Registered variants

| Region | Application | Android application ID | Windows executable |
| --- | --- | --- | --- |
| PL | RustDeskPL | `ru.apiva.rustdesk.pl` | `RustDeskPL.exe` |
| EE | RustDeskEE | `ru.apiva.rustdesk.ee` | `RustDeskEE.exe` |
| RU | RustDeskRU | `ru.apiva.rustdesk.ru` | `RustDeskRU.exe` |

Add future regions to `regions.json`; workflows, Gradle flavors and variant selection are derived from that registry. Region codes use uppercase ISO 3166-1 alpha-2.

## Windows x64

Workflow: **Build RustDesk regional clients (Windows x64)**.

- Current pilot source: upstream RustDesk 1.5.3, pinned commit `95cca3f661f635b3cc85c04935fe8d96d8f432ef`.
- Choose `ALL` or comma-separated region codes in workflow dispatch.
- Each artifact contains the complete portable distribution directory, DLLs, `data`, upstream license, provenance and SHA-256 sums.
- The existing historical RustDeskPL 1.5.0 workflow remains available.

The current Windows icon generator is a prototype. The final shared circular emblem/region-code design is deferred; the icon generator does not define the Android branding.

## Android

Workflow: **Build RustDesk regional clients (Android)**.

- Upstream RustDesk 1.5.5, pinned commit `c8fcee54fa301850cbe22190e0c2dc38ba4f67bf`.
- Android package namespace: `ru.apiva.rustdesk`; each registered region has a unique application ID so all regional apps can be installed simultaneously with separate app data.
- The build relocates upstream Kotlin app classes to the custom namespace. The JNI bridge remains in `ffi.FFI`, matching the upstream Android JNI contract.
- The workflow compiles ARM64, ARMv7 and x86_64 native libraries once, then packages one universal APK per selected region.
- The upstream RustDesk launcher icon is retained for this pilot. The shared circular emblem is deferred.
- The artifact contains one folder per selected region, each with its APK, build provenance, SHA-256 sums, registry and build instructions.

### Android signing limitation

Pilot APKs are signed with the ephemeral Android debug keystore generated on the hosted runner. All variants from the same run share that certificate, but a later workflow run gets a different key and cannot update an earlier installation in place. Uninstalling first deletes that app's local data. These are test APKs, not production or Play Store releases. Before release/update testing, the owner must provision a persistent signing key and keep its private material outside the repository and build artifacts.

No server addresses, keys, passwords or production connection settings are embedded. Configure each app's intended server manually. The URI scheme remains the upstream `rustdesk://`; with multiple regional apps installed, Android may show an app chooser for such links.

## Acceptance and safety

Hosted CI checks package identity, app labels, JNI placement, ABI contents, APK signatures, provenance and checksums. Device-level acceptance still needs to verify simultaneous installation, independent IDs/configuration, permissions, accessibility/input service, boot behavior, actual remote sessions and future in-place updates with the final owner-controlled signing key.

A successful CI build is not a production deployment. No APK is published to Google Play and no device is modified automatically.

Source licensing is unchanged. Every artifact identifies the exact upstream commit and builder revision. This is not an official RustDesk release.
