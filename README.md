# FishingAuto — Online Edition

Private repository. The desktop program runs locally on Windows; use only on servers that allow automation.

## First release (owner)
The release must have tag `v1.6` (or a later version), and exactly two matching assets:
- `FishingAuto.zip` (archive containing `FishingAuto/main.py`, `run.bat`, requirements and assets)
- `SHA256SUMS.txt` (one line: SHA256 followed by two spaces and FishingAuto.zip)

Upload both files on GitHub Releases and publish a non-draft, non-prerelease release. Only publish trusted code. Never replace an existing version tag: create a new tag instead.

## User setup
1. Install GitHub CLI on Windows: `winget install --id GitHub.cli -e`
2. Sign in with your own account: `gh auth login --hostname github.com --web`. You need read access to this private repository.
3. Download `run-online.bat` and `launch-online.ps1` together into one folder.
4. Double-click `run-online.bat`. The launcher checks the latest published release, verifies the SHA256 manifest, installs dependencies through the package's original installer, and launches the local app.

## Options
- `run-online.bat -Offline`: launch cached current version without GitHub.
- `run-online.bat -Rollback`: launch previous cached version. Use -Offline on subsequent launches to remain on that version.
- Data and cached versions: `%LOCALAPPDATA%\FishingAutoOnline`. Shared config is copied between versions.
- No embedded credentials. GitHub CLI stores its own login credentials. The checksum validates transfer integrity, not a malicious release published by a collaborator.
- Windows end-to-end testing is pending. Do not share your token or credentials.

The initial source package must be published separately by the owner; this repository initially contains the launcher only.
