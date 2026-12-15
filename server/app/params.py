"""Reconstruction parameters the web app may set. The client builds its form from GET /api/params/{kind}.

The S2 names are the keys of reconstruction.s2.PARAMS (Petar's method) and are passed to reconstruct() as they are.
The defaults are his tuned values; tests/test_api.py checks they stay equal to reconstruction.s2.PARAMS. Only whole
numbers and true/false, because that is what the client form takes."""
from __future__ import annotations

PARAMS = {
    "s2": {
        "window_px": {"type": "int", "default": 21, "min": 3, "max": 101, "label": "Focus window (px)"},
        "smooth": {"type": "bool", "default": True, "label": "Edge-aware smoothing of the height map"},
        "lam": {"type": "int", "default": 30, "min": 0, "max": 1000, "label": "Smoothing strength"},
        "sigma_i": {"type": "int", "default": 50, "min": 1, "max": 255, "label": "Image edges that stop smoothing (grey levels)"},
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
