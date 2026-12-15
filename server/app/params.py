"""Reconstruction parameters the web app may set. The client builds its form from GET /api/params/{kind}."""
from __future__ import annotations

PARAMS = {
    "s2": {
        "focus_window": {"type": "int", "default": 25, "min": 5, "max": 101, "label": "Focus window (px)"},
        "median": {"type": "int", "default": 15, "min": 1, "max": 51, "label": "Median filter (px)"},
        "subframe": {"type": "bool", "default": True, "label": "Sub-frame focus fit"},
    },
    "s3": {
        "lod_faces": {"type": "int", "default": 150_000, "min": 10_000, "max": 2_000_000,
                      "label": "Faces in the preview model"},
    },
}
DETECTORS = ("il", "se", "both")


def validate_params(kind: str, raw: dict) -> dict:
    """Return the parameters with defaults filled in. Raise ValueError with a plain message for a bad one."""
    spec = PARAMS[kind]
    unknown = sorted(set(raw) - set(spec))
    if unknown:
        raise ValueError(f"unknown parameter(s) for {kind}: {', '.join(unknown)}")
    out = {}
    for name, s in spec.items():
        v = raw.get(name, s["default"])
        if s["type"] == "bool":
            if not isinstance(v, bool):
                raise ValueError(f"{name} must be true or false")
        else:
            if isinstance(v, bool) or not isinstance(v, int):
                raise ValueError(f"{name} must be a whole number")
            if not s["min"] <= v <= s["max"]:
                raise ValueError(f"{name} must be between {s['min']} and {s['max']}")
        out[name] = v
    return out
