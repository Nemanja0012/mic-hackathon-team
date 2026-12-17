import numpy as np
from solution_silk import solve_s2 as _s
def solve_s2(session):
    return _s(session, {'iprobe_A': 1.0e-9, 'image': np.arange(-10.0, 70.01, 9.0)})
