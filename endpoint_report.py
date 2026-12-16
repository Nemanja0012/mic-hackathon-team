"""Visualize all input planes and the height and focus outputs on linked coordinates."""
from pathlib import Path
import json,sys
import numpy as np
from PIL import Image
from zipfile import ZipFile
from bsd_report import draw,plt
from endpoint_check import root,methods

names=['SE2','SE2 + 2 InLens','SE2 + 2 InLens + 8 aBSD','Эталон']
def group_for(d):
    info=json.loads((d/'run.json').read_text())
    ref=-np.load(d/'reference_wd_m.npy').astype(float)*1e6
    ref-=ref.min()
    views=[]
    def add(label,file,extra):
        views.append(dict(label=label,file=d.name+'/'+file,extra=extra))
    for i,key in enumerate(methods+['ref']):
        if i==3:
            h=ref
        else:
            h=np.load(d/(key+'_height.npy')).astype(float)
            h+=np.mean(ref-h)
        file=key+'_map.png'
        if not (d/file).exists():
            plt.imsave(d/file,h,cmap='viridis',vmin=0,vmax=80)
            if i<3:
                plt.imsave(d/(key+'_err.png'),h-ref,cmap='RdBu_r',vmin=-25,vmax=25)
        add('Высота · '+names[i],file,('Эталон' if i==3 else f'RMS {np.std(h-ref):.2f} мкм')+' / 0–80 мкм')
    for i,key in enumerate(methods):
        add('Ошибка · '+names[i],key+'_err.png','Синий −25 мкм / белый 0 / красный +25 мкм')
    for i,key in enumerate(methods[:2]):
        add('В фокусе · '+names[i],key+'_aif.png','Пиксели из SE2, без aBSD')
    h=np.load(d/'max_mask/height_um.npy').astype(float)
    h+=np.mean(ref-h)
    plt.imsave(d/'alternative.png',h,cmap='viridis',vmin=0,vmax=80)
    add('Высота · маска по макс. WD','alternative.png',f'RMS {np.std(h-ref):.2f} мкм / 0–80 мкм')
    add('В фокусе · маска по макс. WD','max_mask/all_in_focus.png','Пиксели SE2, выбор без aBSD')
    for r in info['records']:
        add(r['detector']+' · '+r['file'][:-4],r['file'],f"WD {r['wd_mm']:.6f} мм"+(' / яркость экрана ×2' if r['segment'] else ''))
    return dict(task=d.name,views=views,pitch=info['records'][0]['pixel_nm'],kv=info['kv'])

def panels(seed):
    fig,ax=plt.subplots(2,4,figsize=(16,7.65),layout='constrained')
    fig.suptitle(f'Шёлковая бумага   /   Карты высоты, мкм   /   seed {seed}',fontsize=18,weight='bold')
    for col,label in enumerate(names): ax[0,col].set_title(label)
    for j,t in enumerate(['S2-c','S2-d']):
        d=root/f'{t}_{seed}'
        info=json.loads((d/'run.json').read_text())
        rr=info['records']
        n=len(rr)-10
        pitch=rr[0]['pixel_nm']/1000
        bar=20 if j==0 else 5
        ref=-np.load(d/'reference_wd_m.npy').astype(float)*1e6
        ref-=ref.min()
        for i,key in enumerate(methods+['ref']):
            h=ref if i==3 else np.load(d/(key+'_height.npy')).astype(float)
            h+=np.mean(ref-h)
            im=draw(ax[j,i],h,'viridis',0,80)
            ax[j,i].set_xlabel(f'RMS {np.std(h-ref):.2f} мкм' if i<3 else f'Поле {pitch*2048:.1f} мкм')
        ax[j,0].set_ylabel(t,fontsize=15,weight='bold')
        f,axes=plt.subplots(2,6,figsize=(18,5.7),layout='constrained')
        f.suptitle(f'{t}   /   seed {seed}   /   крайние положения фокуса   /   {info["kv"]:g} кВ',fontsize=16)
        for a,title in zip(axes[0],['SE2','InLens','aBSD A','aBSD B','aBSD C','aBSD D']): a.set_title(title)
        for row,indices in enumerate([[0,n,*range(n+2,n+6)],[n-1,n+1,*range(n+6,n+10)]]):
            for i,idx in enumerate(indices):
                draw(axes[row,i],np.asarray(Image.open(d/rr[idx]['file'])),'gray',0,255 if i<2 else 90,bar,pitch)
            axes[row,0].set_ylabel(f"WD {rr[indices[0]]['wd_mm']:.6f} мм",fontsize=10)
        f.supxlabel('Шкала яркости SE2 и InLens 0–255, всех квадрантов aBSD 0–90. Исходные PNG сохранены без изменений.',fontsize=10)
        f.savefig(root/(d.name+'_raw.png'),dpi=115)
        plt.close(f)
    fig.colorbar(im,ax=ax,shrink=.8,extend='both',label='мкм')
    fig.savefig(root/f'height_{seed}.png',dpi=120)
    plt.close(fig)

def summary(seeds):
    fig,axes=plt.subplots(2*len(seeds),4,figsize=(15.5,3.45*2*len(seeds)+.8),layout='constrained',squeeze=False)
    fig.suptitle('Два крайних WD   /   Шёлковая бумага   /   Высота, мкм',fontsize=17,weight='bold')
    for a,col in zip(axes[0],['All-in-focus  ·  SE2','Маска по двум InLens','Маска по макс. WD','Эталон']):
        a.set_title(col,weight='bold')
    for row,(seed,task) in enumerate((s,t) for s in seeds for t in ['S2-c','S2-d']):
        d=root/f'{task}_{seed}'
        ref=-np.load(d/'reference_wd_m.npy').astype(float)*1e6
        ref-=ref.min()
        pitch=json.loads((d/'run.json').read_text())['records'][0]['pixel_nm']*.001
        a=axes[row,0]
        draw(a,np.asarray(Image.open(d/'max_mask/all_in_focus.png')),'gray',0,255,20 if task=='S2-c' else 5,pitch)
        a.set_ylabel(f'{task}   /   seed {seed}',fontsize=12,weight='bold')
        a.set_xlabel('Маска по макс. WD')
        for j,h in enumerate([np.load(d/'SE2_IL_BSD_height.npy'),np.load(d/'max_mask/height_um.npy'),ref],1):
            hh=h.astype(float)+np.mean(ref-h)
            im=draw(axes[row,j],hh,'viridis',0,80)
            axes[row,j].set_xlabel(f'RMS {np.std(h-ref):.2f} мкм' if j<3 else f'Поле {2048*pitch:.1f} мкм')
    fig.colorbar(im,ax=axes[:,1:],shrink=.65,extend='both',label='Высота, мкм')
    fig.savefig(root/'comparison.png',dpi=110)
    plt.close(fig)

def viewer(groups):
    template=Path(__file__).with_name('bsd_view.html').read_text(encoding='utf8')
    start=template.index('<h1>')
    end=template.index('<select id="zoom"')
    html=template[:start]+"""<h1>Шёлковая бумага · Два крайних WD</h1>
<p id="field"></p><nav><select id="task" aria-label="Поле">"""+''.join('<option>'+g['task'].replace('_',' · seed ')+'</option>' for g in groups)+"""</select>
<button onclick="pair(2,9)">Две маски</button><button onclick="pair(1,2)">Вклад aBSD</button><button onclick="pair(2,3)">Эталон</button><button onclick="pair(7,8)">All-in-focus</button>
<button onclick="pair(11,group.views.length-11)">SE2 min/max</button><button onclick="pair(group.views.length-10,group.views.length-9)">InLens min/max</button>
<button onclick="pair(group.views.length-8,group.views.length-4)">aBSD A min/max</button>"""+template[end:]
    html=html.replace('if(a===18){a=group.views.length-4;b=a+1} ','').replace('pair(2,4)','pair(1,2)')
    links=['metrics.csv','controls.csv','max_mask.csv']+sorted(p.name for p in root.glob('*.png'))
    html=html[:html.index('<a href=')]+' · '.join(f'<a href="{x}">{x}</a>' for x in links)+html[html.index('</footer>'):]
    (root/'viewer.html').write_text(html.replace('__DATA__',json.dumps(groups,ensure_ascii=False)),encoding='utf8')
    with ZipFile(root/'viewer.zip','w') as z:
        for filename in ['viewer.html',*links]:
            z.write(root/filename,filename)
        for g in groups:
            for item in g['views']:
                z.write(root/item['file'],item['file'])
            z.write(root/g['task']/'run.json',g['task']+'/run.json')
    with ZipFile(root/'viewer.zip') as z:
        assert z.testzip() is None
        print(len(z.namelist()),'files verified')

if __name__=='__main__':
    groups=[]
    for seed in sys.argv[1:]:
        panels(seed)
        for task in ['S2-c','S2-d']: groups.append(group_for(root/f'{task}_{seed}'))
    summary(sys.argv[1:])
    viewer(groups)
