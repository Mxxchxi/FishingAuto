# V1.12.5 — Detection Error Fix
- Decode existing 12 PNG templates using Unicode-safe Python reads and OpenCV imdecode.
- Fail before capture if a template is missing, empty, corrupt, mismatched, or dimensionally incompatible. Launcher check and engine startup checks.
- Validate capture/detector frame type, dimensions, channels and dtype; release inputs and report errors on failure.
- Generate asset SHA256 manifest and verify packaged ZIP CRC and template bytes.
- Existing algorithm, assets, settings, UI, keys, and backend unchanged. User-machine root cause and actual game acceptance remain to be confirmed.
