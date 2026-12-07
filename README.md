# RustDesk regional Windows builds

Build independent, unofficial Windows x64 RustDesk clients alongside an existing RustDesk installation. The existing RustDeskPL 1.5.0 workflow is retained as a historical builder.

| Variant | App / Windows service identity | Executable | Icon |
| --- | --- | --- | --- |
| PL | RustDeskPL | RustDeskPL.exe | red PL |
| EE | RustDeskEE | RustDeskEE.exe | blue EE |
| RU | RustDeskRu | RustDeskRu.exe | green RU |

The first universal build targets upstream [RustDesk 1.5.3](https://github.com/rustdesk/rustdesk/tree/95cca3f661f635b3cc85c04935fe8d96d8f432ef). The exact upstream commit and both Cargo/Flutter versions are checked before branding. The branding script changes the default native app name, Windows resource strings, taskbar application ID, and the window/EXE/tray icons. It does not configure servers, passwords, keys, or change remote-access security behavior.

## Build

After the workflow is accepted and merged into the default branch, open **Actions → Build RustDesk regional clients (Windows x64) → Run workflow**.

- Variant: PL, EE, RU, or ALL (default).
- Upstream version: 1.5.3 (default).
- Upstream commit: 95cca3f661f635b3cc85c04935fe8d96d8f432ef (default; full lowercase 40-character commit SHA).

For a later release specify its exact commit and matching numeric version. The build toolchain and branding anchors must be reviewed against upstream first; changing the input is not a guarantee of build compatibility. The initial pilot branch runs all three variants on push. The bridge and upstream WindowInjection helper are shared.

Download the separately named `RustDeskPL-1.5.3-windows-x64`, `RustDeskEE-1.5.3-windows-x64`, and `RustDeskRu-1.5.3-windows-x64` artifacts after a successful run. Extract each directory intact, including its DLLs and data directory. Each contains the upstream license, build provenance, checksums, and the branding source/workflow. Artifacts are unsigned test builds, not signed installers or MSI packages. Optional USB virtual-monitor and printer driver bundles are not included.

## Acceptance

Hosted CI verifies native app identity, EXE metadata, embedded icon palette, and exact packaged icon asset hashes. A separate Windows pilot must validate profile and service separation, tray and taskbar appearance, connection IDs, concurrent operation, reboot/unattended access, UAC, upgrades of the existing PL profile, and update behavior before any production installation. Do not update or stop a sole remote-access channel without a verified fallback. The build is not an installation or deployment.

## Future work

Android is a separate follow-up: unique package IDs, distinct launcher icons and labels, persistent signing identity, update compatibility and Android runtime validation. No APK is built by this Windows workflow.

Source licensing is unchanged. Upstream code and its exact commit, submodule revisions, branding generator and build recipe are identified in the artifacts. This is not an official RustDesk release.
