# V1.12.12 Bait Detection Fix
- Preserve legacy inventory profile; add 0.71-scale compact profile with title-only reference and right-side ROI. Require both anchors from one profile for bait target; suppress ambiguous targets. Thresholds unchanged.
- Offline Detection Preview loads local images, displays selected profile, ROIs, scores and targets; no live capture or input. Explicit crop for known 1922x1112 window capture.
- User's latest screenshot used for compact anchor/ROI calibration. Only title patch retained; no full screenshot or player identifiers uploaded. Native compact modal layout not supplied; its search regions are scaled hypotheses and require real acceptance. Existing click/confirmation guards unchanged.
- Keyboard methods, license, fishing detector, configs and controls unchanged.
