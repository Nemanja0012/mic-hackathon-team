# s2_adaptive_liza

Liza's adaptive method. Nine scout frames find the surface, tin tasks get a stigmator search, then a planned focus
stack with InLens and SE2 and the four aBSD segments at two planes refine the height. Many more frames than
s2_subframe_fit (about 30 to 60), so more instrument time, in exchange for a stack that follows the real surface.

`adaptive.py`, `silk_slopes.py` and `silk_multidetector.py` are her files from the branch `liza/s2-adaptive-focus`,
unchanged. `solver.py` runs the same sequence on the session the app provides, without her practice-only steps.
