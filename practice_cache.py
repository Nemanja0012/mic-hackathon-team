"""Practice-only speedup. Cache only deterministic geometry at identical coordinates.
No changes to EDMORE files, probe, noise, dose, timing, reconstruction or scorer.
"""
from functools import wraps
import numpy as np

def enable():
    from sem_twin import imaging
    original=imaging._geometry
    last=None
    @wraps(original)
    def cache(st,width,height,pixel_m,x,y,v,kv,use3d,p_nm,view_width=None):
        nonlocal last
        key=(imaging.geometry_key(st,width,height,pixel_m),pixel_m,kv,use3d,p_nm,view_width)
        if last is not None and last[0]==key and all(np.array_equal(a,b) for a,b in zip(last[1],(x,y,v))):
            return last[2]
        last=None
        print('Rendering fresh geometry',key[:1],flush=True)
        out=original(st,width,height,pixel_m,x,y,v,kv,use3d,p_nm,view_width)
        last=(key,(x,y,v),out)
        return out
    imaging._geometry=cache
