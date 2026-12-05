# FishingAuto V1.7 — Public distribution

Keep this repository private. Create a separate public repository `Mxxchxi/FishingAuto-Release` for compiled release assets only.

## Owner workflow
1. Extract the V1.7 owner build package on Windows x64. Run `Build_Release.bat` and test `FishingAuto/dist/FishingAuto/FishingAuto.exe` locally.
2. Publish tag `v1.7` (or a new version tag for subsequent builds) in the public distribution repository.
3. Attach `release/FishingAuto-Windows-x64.zip` and `release/SHA256SUMS.txt`. The ZIP must contain `FishingAuto.exe` and its bundled runtime at the archive root; the checksum manifest must contain the SHA-256 hash and filename.
4. Share `FishingAuto_Public_Run.bat` with authorized friends. It uses the public releases API without GitHub authentication or GitHub CLI. No token is embedded.

The public release is accessible to anyone. Compiled Python can be reverse engineered. Do not publish the owner source archive. SHA-256 checks integrity, not publisher authenticity. The new launcher caches releases in `%LOCALAPPDATA%\FishingAutoOnline\public-versions` and supports `-Offline` and `-Rollback`; follow rollback with offline launches to stay on that version. Configuration is shared via `%LOCALAPPDATA%\FishingAutoOnline\config.json`.

Windows executable build and runtime testing are pending. Use only on servers that permit automation.
