"""Make a local viewer and zip. Keep raw PNGs unchanged."""
from bsd_report import root,keys,labels,plt,np,json,ZipFile,ZIP_DEFLATED
from pathlib import Path
import sys

def package(seed):
    groups=[]
    for x in 'cd':
        d=root/f'S2-{x}_{seed}'
        log=json.loads((d/'run.json').read_text())
        ref=-np.load(d/'reference_wd_m.npy').astype(float)*1e6
        ref-=ref.min()
        views=[]
        def item(label,file,extra=''):
            views.append(dict(label=label,file=d.name+'/'+file,extra=extra))
        for i,k in enumerate(keys+['ref']):
            if i<3:
                h=np.load(d/(k+'_height.npy')).astype(float)
                h+=np.mean(ref-h)
                text=f"RMS {np.std(h-ref):.2f} мкм"
            else:
                h=ref
                text='Высота эталона'
            plt.imsave(d/(k+'_map.png'),h,cmap='viridis',vmin=0,vmax=80)
            item('Высота · '+labels[i],k+'_map.png',text+'   /   0–80 мкм')
            if i<3:
                plt.imsave(d/(k+'_err.png'),h-ref,cmap='RdBu_r',vmin=-25,vmax=25)
        for i,k in enumerate(keys):
            item('Ошибка · '+labels[i],k+'_err.png','Синий −25 мкм   /   белый 0   /   красный +25 мкм')
        for i,k in enumerate(keys):
            item('В фокусе · '+labels[i],k+'_aif.png','Сборка из реальных кадров SE2')
        for r in log['records']:
            b=r['detector']=='aBSD'
            item(r['detector']+' · '+r['file'][:-4],r['file'],f"WD {r['wd_mm']:.6f} мм"+('   /   яркость экрана ×2' if b else ''))
        groups.append(dict(task=log['task'],views=views,pitch=log['records'][0]['pixel_nm'],kv=log['kv']))
    html=Path(__file__).with_name('bsd_view.html').read_text(encoding='utf8')
    (root/'viewer.html').write_text(html.replace('__DATA__',json.dumps(groups,ensure_ascii=False)).replace('__SEED__',str(seed)),encoding='utf8')
    with ZipFile(root/'silk_viewer.zip','w') as archive:
        for name in ['viewer.html','metrics.csv','height.png','error.png','slopes.png','S2-c_raw.png','S2-d_raw.png']:
            archive.write(root/name,name)
        for group in groups:
            for item in group['views']:
                path=item['file']
                archive.write(root/path,path)
            archive.write(root/f"{group['task']}_{seed}/run.json",f"{group['task']}_{seed}/run.json")
    with ZipFile(root/'silk_viewer.zip') as z:
        assert z.testzip() is None
    print('Verified',sum(len(g['views']) for g in groups),'views')
if __name__=='__main__': package(int(sys.argv[1]))
