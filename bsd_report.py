"""Audit paired SE2 / InLens / BSD practice data and create calibrated comparison panels."""
from pathlib import Path
import json,os,csv,sys
from zipfile import ZipFile,ZIP_DEFLATED
from PIL import Image
import numpy as np
from scipy.ndimage import gaussian_filter, maximum_filter, minimum_filter
root=Path(__file__).resolve().parents[1]/'silk-BSD'
os.environ.setdefault("MPLCONFIGDIR",str(root/'.mpl'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
plt.rcParams.update({'font.size':11,'axes.titleweight':'medium','text.color':'#182c38',
                     'axes.labelcolor':'#182c38','axes.titlecolor':'#182c38','figure.facecolor':'#f7f9f9'})
keys=['SE2','SE2_IL','SE2_IL_BSD']
labels=['Только SE2','SE2 + InLens','SE2 + InLens + aBSD','Эталон двойника']
def draw(ax,a,cmap,lo,hi,bar=None,pitch=None):
    im=ax.imshow(a,cmap=cmap,vmin=lo,vmax=hi)
    ax.set_xticks([]);ax.set_yticks([])
    for sp in ax.spines.values(): sp.set_visible(False)
    if bar:
        ax.plot([80,80+bar/pitch],[1430,1430],lw=5,color='black')
        ax.plot([80,80+bar/pitch],[1430,1430],lw=3,color='white')
        ax.text(78,1360,f'{bar} мкм',color='white',fontsize=10,bbox=dict(facecolor='black',alpha=.65,edgecolor='none',pad=2))
    return im

def audit(d):
    log=json.loads((d/'run.json').read_text())
    rr=log['records']; t=log['task']
    n=5 if t=='S2-c' else 11
    assert len(rr)==n+5 and [r['segment'] for r in rr[-4:]]==list('ABCD')
    assert [r['detector'] for r in rr]==['SE2']*n+['InLens']+['aBSD']*4
    assert len(set(r['pixel_nm'] for r in rr))==1 and len(set(r['wd_mm'] for r in rr[-4:]))==1
    assert rr[n]['wd_mm']==rr[n-1]['wd_mm']
    pitch=rr[0]['pixel_nm']/1000
    ws=np.array([r['wd_mm'] for r in rr[:n]],np.float32)
    assert abs((ws[-1]-ws[0])*1000-60)<.001
    images=[np.asarray(Image.open(d/r['file'])) for r in rr]
    assert all(a.shape==(1536,2048) for a in images)
    true=-np.load(d/'reference_wd_m.npy').astype(float)*1e6
    true-=true.min()
    estimates=[];rows=[]
    for j,k in enumerate(keys):
        h=np.load(d/(k+'_height.npy')).astype(float)
        wd=np.load(d/(k+'_wd.npy'))
        img=np.asarray(Image.open(d/(k+'_aif.png')))
        ok=np.zeros(wd.shape,bool)
        for w,f in zip(ws,images[:n]):
            ok|=(wd==w)&(img==f)
        assert ok.all() and np.isfinite(h).all()
        h+=np.mean(true-h)
        estimates.append(h)
        sc=log['scores'][k]
        assert abs(np.std(h-true)-sc['height_rms_nm']/1e3)<.001
        rows.append(dict(task=t,seed=log['seed'],method=k,frames=n+[0,1,5][j],
                         focus_pct=sc['in_focus_fraction']*100,rms_um=sc['height_rms_nm']/1e3,
                         median_abs_error_um=float(np.median(abs(h-true))),score=sc['score'],time_s=sc['time_s']))
    bar=20 if n==5 else 5
    fig,axs=plt.subplots(2,3,figsize=(14,7.9),layout='constrained')
    fig.suptitle(f"{t}   /   Исходные кадры   /   {log['kv']:g} кВ   /   поле {pitch*2048:.1f} мкм   /   seed {log['seed']}",fontsize=17,weight='bold')
    a,b=tuple(np.percentile(np.stack(images[-4:]),[.1,99.9]))
    for ax,idx in zip(axs.flat,[np.argmin(abs(ws-rr[-1]['wd_mm'])),n,n+1,n+2,n+3,n+4]):
        rec=rr[idx]
        name=rec['detector']+('  '+rec['segment'] if rec['segment'] else '')
        ax.set_title(f"{name}    ·    WD {rec['wd_mm']:.6f} мм")
        draw(ax,images[idx],'gray',*( (a,b) if idx>n else (0,255)),bar,pitch)
    fig.supxlabel(f'Яркость SE2 и InLens 0–255   ·   единая шкала для четырёх сегментов aBSD {a:.0f}–{b:.0f}',fontsize=10)
    fig.savefig(root/(t+'_raw.png'),dpi=130);plt.close(fig)
    # Reference gradients only for evaluation, away from height jumps.
    with np.load(d/'slopes.npz') as z:
        p,q,cf=z['p'],z['q'],z['confidence']
    sigma=2
    ty,tx=np.gradient(gaussian_filter(true,sigma),pitch)
    valid=(cf>.25)&(maximum_filter(true,11)-minimum_filter(true,11)<4)&(true>3)&(np.hypot(tx,ty)<2)
    cor=[np.corrcoef(a[valid],b[valid])[0,1] for a,b in [(p,tx),(q,ty)]]
    print(t,'valid %',valid.mean()*100,'correlation',cor,'rms correction',np.std(estimates[2]-estimates[1]))
    return t,rows,estimates,true,p,q,cf,cor

def report(seed):
    ds=[root/f'S2-{s}_{seed}' for s in 'cd']
    data=[audit(d) for d in ds]
    with (root/'metrics.csv').open('w',newline='') as file:
        w=csv.DictWriter(file,fieldnames=data[0][1][0].keys())
        w.writeheader()
        for _,rows,*_ in data:w.writerows(rows)
    for mode in ['height','error','slopes']:
        fig,axes=plt.subplots(2,4,figsize=(16,7.7),layout='constrained')
        title={'height':'Высота поверхности, мкм','error':'Ошибка высоты, мкм   /   оценка минус эталон','slopes':'Наклоны aBSD и поправка высоты'}[mode]
        fig.suptitle(f"Шёлковая бумага   /   {title}   /   seed {seed}",fontsize=17,weight='bold')
        for j,(t,rows,hs,ref,p,q,cf,cor) in enumerate(data):
            axes[j,0].set_ylabel(t,fontsize=15,weight='bold')
            for i,ax in enumerate(axes[j]):
                if mode=='slopes':
                    ax.set_title(['Наклон по X','Наклон по Y (вниз)','Вес сигнала','Поправка aBSD, мкм'][i])
                    arr=[p,q,cf,hs[2]-hs[1]][i]
                    im=draw(ax,arr,['RdBu_r','RdBu_r','gray','RdBu_r'][i],[-1,-1,0,-2][i],[1,1,1,2][i])
                    fig.colorbar(im,ax=ax,shrink=.65)
                    if i<2: ax.set_xlabel(f'Корреляция с эталоном  {cor[i]:.2f}')
                    continue
                if j==0: ax.set_title(labels[i] if i<3 or mode=='height' else 'Вклад aBSD в ошибку')
                if mode=='height':
                    im=draw(ax,(hs+[ref])[i],'viridis',0,80)
                elif i<3:
                    im=draw(ax,hs[i]-ref,'RdBu_r',-25,25)
                else:
                    im2=draw(ax,abs(hs[2]-ref)-abs(hs[1]-ref),'RdBu_r',-2,2)
                    fig.colorbar(im2,ax=ax,shrink=.7,extend='both')
                ax.set_xlabel(f"RMS {rows[i]['rms_um']:.3f} мкм" if i<3 else
                              ('Поле '+('200,7' if j==0 else '50,2')+' мкм' if mode=='height' else 'Синий — улучшение, красный — ухудшение'),fontsize=10)
        if mode!='slopes':fig.colorbar(im,ax=axes if mode=='height' else axes[:,:3],shrink=.75,extend='both',label='мкм')
        fig.savefig(root/f'{mode}.png',dpi=120)
        plt.close(fig)
if __name__=='__main__': report(int(sys.argv[1]))
