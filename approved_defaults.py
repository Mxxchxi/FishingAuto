"""Approved defaults; persisted config remains authoritative."""
APPROVED = {
    "window": "FiveM",
    "start_key": "7",
    "minigame_control": "LMB",
    "restart_delay": 12,
    "timeout": 100,
    "fps": 120,
    "deadband": 5,
    "prediction": 1.0,
    "hook_ms": 100,
    "start_ms": 100,
    "bite_rearm": 1,
    "result_timeout": 8,
    "control_strength": 2.0,
    "distance_response": 1.4,
    "velocity_smoothing": 0.2,
    "velocity_limit": 1000,
    "mini_threshold": 0.85,
    "bite_threshold": 0.72,
    "success_threshold": 0.72,
    "failure_threshold": 0.8,
    "wait_threshold": 0.77,
    "wait_cancel_threshold": 0.83,
    "fish_threshold": 0.8,
    "bar_threshold": 0.85,
    "auto_fishing": True,
    "auto_minigame": True,
    "auto_restart": True,
    "auto_recovery": True,
    "debug": True,
    "dry_run": False,
    "show_overlay": True,
    "overlay_tube": True,
    "overlay_bar": True,
    "overlay_fish": True,
    "overlay_deadband": False,
    "overlay_status": True
}
HIDDEN = frozenset(["minigame_control","restart_delay","timeout","hook_ms","start_ms","bite_rearm","result_timeout","bite_threshold","success_threshold","failure_threshold","wait_threshold","wait_cancel_threshold","auto_restart","auto_recovery","debug","dry_run"])

def apply(defaults):
    missing = APPROVED.keys() - defaults.keys()
    if missing:
        raise RuntimeError("Unknown approved settings: " + repr(sorted(missing)))
    # Validation uses the original default types for numeric conversion.
    # Preserve them (e.g. float restart_delay must still accept 0.5).
    for key, value in APPROVED.items():
        original = defaults[key]
        if isinstance(original, (int, float)) and not isinstance(original, bool):
            defaults[key] = type(original)(value)
        else:
            defaults[key] = value
