"""Compare matched paper fields with the earlier endpoint runs."""
import csv
from pathlib import Path
from statistics import mean

root=Path(__file__).resolve().parents[1]/'adaptive-results'

def rows(p):
    with p.open() as f:
        return list(csv.DictReader(f))

def summarize():
    old=rows(root.parent/'silk-paired'/'paired.csv')
    new=rows(root/'metrics_17.csv')+rows(root/'metrics_23.csv')
    with (root/'paper_comparison.csv').open('w',newline='') as f:
        out=csv.writer(f)
        out.writerow(['task','method','fields','frames','time_s','focus_pct','rms_um','score'])
        for task in ['S2-c','S2-d']:
            for name in ['Current','Adaptive']:
                data=[r for r in (old if name=='Current' else new) if r['task']==task and r.get('method',name)==name]
                assert sorted(r['seed'] for r in data)==['17','23']
                cols=['frames_with_control' if name=='Current' else 'frames','time_s','focus_pct',
                      'rms_um' if name=='Current' else 'bsd_rms_um','score']
                out.writerow([task,'Previous' if name=='Current' else name,len(data),
                              *[mean(float(r[k]) for r in data) for k in cols]])

if __name__=='__main__': summarize()
