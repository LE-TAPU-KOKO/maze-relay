"""Shared precedence for dispatch and exposure-free operator diagnostics."""

def guard_reason(stop, safe_mode, weighted=False, size=30):
    if stop:
        return "emergency_stop"
    if safe_mode:
        return "segment_override"
    if weighted:
        return "weighted_terrain"
    if size != 30:
        return "unsupported_pair_size"
    return None
