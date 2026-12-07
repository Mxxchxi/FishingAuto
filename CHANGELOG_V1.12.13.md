# V1.12.13 FHD Standard
- Require exact 1920x1080 physical game-client dimensions for Test L, Test Refill, and every refill observation/input guard. Non-FHD auto refill is deferred while the original fishing engine continues; a new safe completed round is required when returning to FHD.
- Preserve the calibrated 960x540 internal reference grid (fixed half-resolution of FHD), both existing FHD inventory UI profiles, templates, thresholds, and input settings. No additional scale support or arbitrary resizing of non-FHD game input. Offline preview accepts FHD client images or explicit known 1922x1112 window crop only.
- Existing configs, license, fishing controls/detector, UI DPI support unchanged. Live compact modal acceptance and repeated real-game refill tests remain pending.
