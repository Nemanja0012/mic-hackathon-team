"""Small deterministic checks without a running SEM."""
import numpy as np
import pytest
from adaptive import plan, reconstruct, centroid


def test_auto_range():
    x=np.linspace(-10,70,9)
    narrow=np.zeros((9,12,12),np.float32)
    narrow[3]=5
    broad=narrow.copy()
    broad[1,:4]=9
    broad[7,-4:]=9
    a=plan(narrow,x,7)
    b=plan(broad,x,7)
    assert np.ptp(a)<np.ptp(b)
    assert len(a)<len(b)
    assert len(plan(broad,x,33))<len(b)
    assert np.all(np.diff(a)>0)


def test_flat_curves():
    curve=np.ones((9,10,10),np.float32)
    assert np.all(centroid(curve)==4)
    assert np.ptp(plan(curve,np.arange(9.),4))==8


@pytest.mark.parametrize('paper',[False,True])
def test_source_pixels(paper):
    rng=np.random.default_rng(123)
    frames=rng.integers(110,200,(2,5,96,96),dtype=np.uint8)
    h,mask,idx,lens,img=reconstruct(frames,np.arange(5.),21,paper)
    assert np.isfinite(h).all()
    assert np.all((idx>=0)&(idx<5))
    for i in range(5):
        assert np.array_equal(img[idx==i],frames[int(paper),i][idx==i])
        assert np.array_equal(lens[idx==i],frames[0,i][idx==i])
