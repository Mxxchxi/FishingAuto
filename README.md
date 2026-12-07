# FishingAuto V1.13 — development candidate

The last customer release remains V1.12.14. V1.13 work is staged on v1.13-development. Run build.bat on Windows x64 to build the candidate after regression tests. Do not distribute as final until all acceptance criteria are met. Original licensed startup remains required. Configuration and diagnostic logs are stored in %LOCALAPPDATA%\\FishingAuto when frozen. An existing configuration is copied and backed up without overwriting the original. Existing keys can be entered again or placed beside the executable as key.txt. Do not commit user keys or configuration.

Historical launchers remain compatible with V1.12.14. New update integration and end-to-end Windows acceptance are pending.

Candidate UI now includes Thai/English, six themes and local preferences, side-by-side update staging with SHA-256 verification, and a Windows CI manual-capture generator. Full live license activation, old installed client migration, update restart/rollback and visual verification of the guides still require acceptance. The CI artifact is not a customer Release.
