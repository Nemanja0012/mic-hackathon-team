"""Height from a stage-tilt stereo pair (classical: rectification + semi-global matching + sub-pixel refinement).

Geometry (checked against the twin's per-pixel world positions, residual 0.02 px on S2-c): tilting the stage by T
about its x axis moves a point at height z by -z sin(T) / pixel along the image direction e of the stage +y axis,
and shrinks image distances along e by cos(T). Rotate both frames so that e is the +x axis, stretch the tilted one
by 1 / cos(T) along x, and the remaining displacement is a pure x disparity proportional to height.
"""
import math

import cv2
import numpy as np


def stage_y_dir(angle_deg):
    """Image direction (unit vector, x right / y down in array coordinates) of the stage +y axis.
    image_angle_deg a: image vector (u, v) (v up) is (cos a u - sin a v, sin a u + cos a v) on the stage."""
    a = math.radians(angle_deg)
    # stage +y = (0, 1): solve for the image vector (u, v_up): u = sin a, v_up = cos a; array y is down
    return np.array([math.sin(a), -math.cos(a)])


def rect_maps(shape, e, scale_x=1.0, pad=0):
    """Maps that rotate a frame so that the image direction e becomes +x (about the frame centre), with an extra
    scale along x, into an output of the same size plus pad on each side in x."""
    H, W = shape
    cx, cy = (W - 1) / 2, (H - 1) / 2
    ex, ey = e
    # output pixel (X, Y) relative to centre -> along e by X/scale_x, perpendicular by Y
    Wo = W + 2 * pad
    X, Y = np.meshgrid(np.arange(Wo, dtype=np.float32) - (Wo - 1) / 2, np.arange(H, dtype=np.float32) - cy)
    Xs = X / scale_x
    px, py = -ey, ex                                       # perpendicular (rotated +90 in array coordinates)
    mx = (cx + Xs * ex + Y * px).astype(np.float32)
    my = (cy + Xs * ey + Y * py).astype(np.float32)
    return mx, my


def rectify(img, e, scale_x=1.0, pad=0):
    mx, my = rect_maps(img.shape, e, scale_x, pad)
    return cv2.remap(img.astype(np.float32), mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0), (mx, my)


def unrectify(a, shape, e, pad=0, fill=np.nan):
    """Values on the rectified grid of the reference (scale 1) back onto the frame's pixels."""
    H, W = shape
    cx, cy = (W - 1) / 2, (H - 1) / 2
    X, Y = np.meshgrid(np.arange(W, dtype=np.float32) - cx, np.arange(H, dtype=np.float32) - cy)
    ex, ey = e
    px, py = -ey, ex
    # frame offset (X, Y) = Xs e + Yr p  ->  Xs = X ex + Y ey, Yr = X px + Y py
    Wo = a.shape[1]
    mx = (X * ex + Y * ey + (Wo - 1) / 2).astype(np.float32)
    my = (X * px + Y * py + cy).astype(np.float32)
    return cv2.remap(a.astype(np.float32), mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=float(fill))


def to8(a, lo=None, hi=None):
    lo = np.percentile(a, 0.5) if lo is None else lo
    hi = np.percentile(a, 99.5) if hi is None else hi
    return np.clip((a - lo) / max(hi - lo, 1e-6) * 255, 0, 255).astype(np.uint8)


def coarse_offset(Rr, Vr, k, span_um=100.0, f=4):
    """Global x shift (px) of Vr against Rr: the disparity histogram's centre, by testing shifts on images reduced
    by f (band-passed), returning the shift with the best mean correlation over the frame's middle."""
    a = cv2.resize(Rr, None, fx=1 / f, fy=1 / f, interpolation=cv2.INTER_AREA)
    b = cv2.resize(Vr, None, fx=1 / f, fy=1 / f, interpolation=cv2.INTER_AREA)
    a = a - cv2.GaussianBlur(a, (0, 0), 3); b = b - cv2.GaussianBlur(b, (0, 0), 3)
    n = int(span_um * k / f) + 8
    best, arg = -1e9, 0
    H, W = a.shape
    sc = []
    for s in range(-n, n + 1):
        if s >= 0:
            x, y = a[:, n + s:W - n + s], b[:, n:W - n]
        else:
            x, y = a[:, n + s:W - n + s], b[:, n:W - n]
        sc.append(float((x * y).mean()))
    sc = np.array(sc)
    return sc, np.arange(-n, n + 1) * f
