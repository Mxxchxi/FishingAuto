# V1.12.8 Refill Focus & Detection Diagnostics
- One-shot Test Refill automatically locates the configured game window, restores if minimized, requests normal Windows foreground activation and verifies it. No countdown or forced input to another window; fail if multiple matches or activation denied.
- 10-second per-phase timeout, stable image verification retained. Log actual scores, thresholds and normalized match positions; latest validated game-client screenshot and JSON saved locally on refill failure, overwriting the previous pair. No network upload. Do not lower thresholds or blindly retry.
- Existing fishing algorithm, templates, settings and license unchanged. Real machine focus and actual bait detection acceptance still required.
