"""Bundle floating-point TIFFs and full resolution source-pixel composites."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import io
import numpy as np
from PIL import Image

root=Path(__file__).resolve().parents[1]/'adaptive-results'


def bundle():
    with ZipFile(root/'S2-results.zip','w',compression=ZIP_DEFLATED,compresslevel=1) as archive:
        archive.writestr('README.txt',
            'AIF is an 8-bit composite of actual recorded pixels.\n'
            'Height is in micrometres relative to the largest main WD, increasing towards the column.\n'
            'WD is the recorded working distance in mm of each AIF pixel.\n'
            'Open the 32-bit floating point TIFFs in Fiji. Pixel size in nm is in result.json.\n'
            'The reference is from a practice twin, shifted to minimum zero.\n'
            'Validation removes one constant height offset. Raw acquisition frames are excluded.\n')
        for seed in (17,23):
            for suffix in 'abcd':
                key=f'S2-{suffix}_{seed}'
                d=root/('tuned' if suffix in 'ab' else 'final')/key
                for file in ('aif.png','result.json'):
                    archive.write(d/file,f'{key}/{file}')
                for name in ('height_um','wd_mm','reference_wd_m'):
                    arr=np.load(d/(name+'.npy'))
                    if name=='reference_wd_m':
                        arr=(arr.max()-arr)*1e6
                        name='reference_um'
                    arr=arr.astype('float32')
                    buf=io.BytesIO()
                    Image.fromarray(arr).save(buf,format='TIFF')
                    buf.seek(0)
                    assert np.array_equal(np.asarray(Image.open(buf)),arr)
                    archive.writestr(f'{key}/{name}.tif',buf.getvalue())
            for file in (f'panel_{seed}.png',f'metrics_{seed}.csv'):
                archive.write(root/file,file)
        archive.write(root/'paper_comparison.csv','paper_comparison.csv')


if __name__=='__main__': bundle()
