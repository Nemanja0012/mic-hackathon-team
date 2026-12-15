"""Episode: one task and one seed on a metered, logged microscope (docs/decisions/0003, sections 1 and 8).

While a solver runs, the bench puts an InstrumentProxy in place of ``session.twin``. The proxy passes every
SmartSEM call through to the real object and writes it to ``trace.jsonl``. Each grabbed frame is saved to
``frames/`` with a JPEG thumbnail in ``thumbs/``. Calls that read hidden state raise TruthAccessError. The real
object is put back before scoring.

The mlm3 helpers (``grab``, ``set_kv``, ``move_stage``, ``session.goto_region``) and ``acquisition/`` only use
``session.twin``, so they work unchanged and are logged too.
"""
from __future__ import annotations

import json
import time
from contextlib import contextmanager
from pathlib import Path

import numpy as np

# Calls that do not exist on the real microscope and read the hidden state (truth, probe model, seeds).
BLOCKED_CALLS = ("TwinTruth", "TwinLastTruth", "TwinProbe", "TwinColumn", "TwinSet", "TwinRandomize")
# Attributes of the real object that lead to the hidden state (the harness's GeminiSEM is ``.sem``).
BLOCKED_ATTRS = ("sem",)
STATE_AFTER = ("MoveStage",)          # v0: state only on frames and after stage moves
THUMB_WIDTH = 256


class TruthAccessError(PermissionError):
    """A solver asked for something the real microscope does not have (truth, probe model, hidden seeds)."""


def _jsonable(v):
    if isinstance(v, (str, bool)) or v is None:
        return v
    if isinstance(v, (int, np.integer)):
        return int(v)
    if isinstance(v, (float, np.floating)):
        return float(v)
    if isinstance(v, (list, tuple)):
        return [_jsonable(x) for x in v]
    if isinstance(v, dict):
        return {str(k): _jsonable(x) for k, x in v.items()}
    if isinstance(v, np.ndarray) and v.size <= 16:
        return _jsonable(v.tolist())
    return repr(v)[:200]


def read_state(twin) -> dict:
    """Full instrument state through SmartSEM calls on the real object (not logged, no instrument time)."""
    def get(name):
        try:
            code, v = twin.Get(name, 0)
        except Exception:
            return None
        return v if code == 0 else None

    def num(name, scale=1.0, nd=6):
        v = get(name)
        try:
            return round(float(v) * scale, nd)
        except (TypeError, ValueError):
            return None

    try:
        _, x, y, z, t, r, _m = twin.GetStagePosition()
        stage = [round(float(x) * 1e3, 6), round(float(y) * 1e3, 6), round(float(z) * 1e3, 6)]
        tilt, rot = round(float(t), 4), round(float(r), 4)
    except Exception:
        stage, tilt, rot = None, None, None
    return {"wd_mm": num("AP_WD", 1e3), "kv": num("AP_ACTUALKV", 1e-3, 4), "mag": num("AP_MAG", 1.0, 2),
            "tilt_deg": tilt, "rot_deg": rot, "stage_mm": stage, "detector": get("DP_DETECTOR_TYPE"),
            "aperture_um": num("AP_APERTURESIZE", 1e6, 2), "store": get("DP_IMAGE_STORE"),
            "pixel_nm": num("AP_PIXEL_SIZE", 1e9, 4), "scan_rate": get("DP_SCANRATE")}


class Recorder:
    """Writes the trace, the frames and the thumbnails of one episode into its run folder."""

    def __init__(self, run_dir: Path, clock):
        self.run_dir = Path(run_dir)
        self.clock = clock                      # function: instrument time so far (s)
        (self.run_dir / "frames").mkdir(parents=True, exist_ok=True)
        (self.run_dir / "thumbs").mkdir(parents=True, exist_ok=True)
        self.trace_path = self.run_dir / "trace.jsonl"
        self._f = open(self.trace_path, "a", encoding="utf-8")
        self.i = 0
        self.t0_wall = time.time()
        self.frames = []                        # meta.json entries
        self.last_frame_shape = None
        self.last_frame_state = None

    def close(self):
        if not self._f.closed:
            self._f.close()

    def event(self, kind, name, args=None, result=None, state=None, frame=None, thumb=None, ref=None,
              t_clock_before=None, **extra):
        t = float(self.clock())
        ev = {"i": self.i, "t_clock_s": round(t, 4), "t_wall_s": round(time.time() - self.t0_wall, 3),
              "kind": kind, "name": name, "args": _jsonable(args or {}), "result": _jsonable(result),
              "state": state, "frame": frame, "thumb": thumb, "ref": ref}
        if t_clock_before is not None:
            ev["dt_clock_s"] = round(t - float(t_clock_before), 4)
        ev.update({k: _jsonable(v) for k, v in extra.items()})
        self._f.write(json.dumps(ev) + "\n")
        self._f.flush()
        self.i += 1
        return ev

    def save_frame(self, img: np.ndarray):
        """Save a grabbed frame and its thumbnail. Returns (frame, thumb) paths relative to the run folder."""
        from PIL import Image
        n = len(self.frames)
        frame, thumb = "frames/%03d.png" % n, "thumbs/%03d.jpg" % n
        im = Image.fromarray(np.asarray(img, dtype=np.uint8))
        im.save(self.run_dir / frame, compress_level=1)
        h = max(1, round(im.height * THUMB_WIDTH / im.width))
        im.resize((THUMB_WIDTH, h), Image.BILINEAR).save(self.run_dir / thumb, quality=80)
        return frame, thumb

    def add_frame_entry(self, frame, state, shape):
        self.frames.append({"file": frame, "wd_mm": state.get("wd_mm"), "tilt_deg": state.get("tilt_deg"),
                            "rot_deg": state.get("rot_deg"), "stage_mm": state.get("stage_mm"),
                            "kv": state.get("kv"), "mag": state.get("mag"), "detector": state.get("detector"),
                            "pixel_nm": state.get("pixel_nm"), "t_clock_s": round(float(self.clock()), 4)})
        self.last_frame_shape = tuple(int(v) for v in shape)
        self.last_frame_state = state

    def meta(self, task, seed, instrument_time_s) -> dict:
        """meta.json in the frame-set format of INTERFACES.md. kind: focus_stack if only the WD changed, else
        tilt_series if only tilt, rotation and stage moved, else episode."""
        F = self.frames
        same = lambda k: len({json.dumps(f.get(k)) for f in F}) <= 1   # noqa: E731
        fixed = all(same(k) for k in ("kv", "mag", "detector"))
        if fixed and all(same(k) for k in ("tilt_deg", "rot_deg", "stage_mm")):
            kind = "focus_stack"
        elif fixed and not (same("tilt_deg") and same("rot_deg")):
            kind = "tilt_series"
        else:
            kind = "episode"
        last = F[-1] if F else {}
        h, w = self.last_frame_shape or (0, 0)
        return {"kind": kind, "task": task, "seed": int(seed), "kv": last.get("kv"), "mag": last.get("mag"),
                "pixel_nm": last.get("pixel_nm"), "detector": last.get("detector"),
                "aperture_um": (self.last_frame_state or {}).get("aperture_um"), "image_size": [w, h],
                "instrument_time_s": round(float(instrument_time_s), 4), "frames": F}


class InstrumentProxy:
    """Stands in for the session's SmartSEM object while a solver runs: logs every call, saves every frame,
    refuses the calls that read hidden state."""

    def __init__(self, twin, recorder: Recorder):
        object.__setattr__(self, "_twin", twin)
        object.__setattr__(self, "_rec", recorder)

    def __getattr__(self, name):
        if name in BLOCKED_CALLS or name in BLOCKED_ATTRS:
            self._rec.event("call", name, result="refused")
            raise TruthAccessError("%s reads hidden state and is not available to solvers" % name)
        if name.startswith("_"):
            raise AttributeError(name)
        attr = getattr(self._twin, name)
        if not callable(attr):
            return attr

        def call(*args):
            t_before = self._rec.clock()
            out = attr(*args)
            state = read_state(self._twin) if name in STATE_AFTER else None
            self._rec.event("call", name, args=list(args), result=out, state=state, t_clock_before=t_before)
            return out

        call.__name__ = name
        return call

    def __setattr__(self, name, value):
        if name in BLOCKED_ATTRS or name.startswith("_"):
            raise TruthAccessError("setting %s is not available to solvers" % name)
        setattr(self._twin, name, value)

    def Grab(self, *args):
        """SmartSEM Grab(x, y, width, height, reduction, filename): grab through the real object, then keep a copy
        of the file it wrote as the next frame of the episode."""
        from PIL import Image
        rec = self._rec
        t_before = rec.clock()
        code = self._twin.Grab(*args)
        frame = thumb = None
        state = read_state(self._twin)
        if code == 0 and len(args) >= 6:
            img = np.array(Image.open(str(args[5])))
            frame, thumb = rec.save_frame(img)
            rec.add_frame_entry(frame, state, img.shape)
        rec.event("frame" if frame else "call", "Grab", args=list(args), result="ok" if code == 0 else code,
                  state=state, frame=frame, thumb=thumb, t_clock_before=t_before)
        return code


class Episode:
    """What a solver gets: the task, the seed, the task's settings, the session (whose ``twin`` is the logged
    proxy while ``solve()`` runs), the instrument clock, a scratch folder and a notes log."""

    def __init__(self, session, run_dir, workdir, spec=None):
        self.session = session
        self.task = session.task
        self.seed = int(session.seed)
        self.spec = dict(spec or {})
        self.workdir = Path(workdir)
        self.workdir.mkdir(parents=True, exist_ok=True)
        self.run_dir = Path(run_dir)
        self.recorder = Recorder(self.run_dir, lambda: self.session.clock_s)
        self.scope = None                       # the proxy while guarded() is active

    @property
    def clock_s(self) -> float:
        return float(self.session.clock_s)

    def log(self, event: str, **fields) -> None:
        """Free-form note into the trace."""
        self.recorder.event("note", event, args=fields)

    @contextmanager
    def guarded(self):
        """Put the proxy in place of session.twin; always put the real object back."""
        real = self.session.twin
        proxy = InstrumentProxy(real, self.recorder)
        self.session.twin = proxy
        self.scope = proxy
        try:
            yield proxy
        finally:
            self.session.twin = real
            self.scope = None

    def close(self):
        self.recorder.close()
