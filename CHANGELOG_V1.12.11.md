# V1.12.11 Trunk Toggle Diagnostics
- Default for new/missing settings: Scan Code, 30ms hold; permitted hold 10–1000ms, existing saved config remains authoritative (Reset Refill or set manually to use new default).
- Log requested and measured host-side key hold, block second L attempt in each refill, retain key-up cleanup and focus/geometry guards. No auto retries.
- Observe inventory/storage marker transitions after L release. Require 5 consecutive samples before auto refill, 10 for Test L; stop if markers disappear twice after appearing, including before bait selection. No claim that transient changes prove a physical trunk closure. Brief events between samples may be missed.
- Regression and synthetic transition tests. Live game acceptance pending. Existing detector, assets, fishing control and licensing unchanged.
