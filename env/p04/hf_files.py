import subprocess as sp, json, hashlib, concurrent.futures as cf, time
from pathlib import Path
def get(url,p,offset=0,end=None):
    if p.exists() and end is not None and p.stat().st_size==end-offset+1:return
    for j in range(7):
        cmd=['curl','--connect-timeout','12','--speed-limit','1024','--speed-time','40','--max-time','420','-fsSL','-o',str(p)]
        if end is not None:cmd+=['--range',f'{offset}-{end}','--max-filesize',str(end-offset+1)]
        if not sp.run(cmd+[url]).returncode and (end is None or p.stat().st_size==end-offset+1):return
        time.sleep(1+j)
    raise RuntimeError(url)
def hf(repo,prefix,paths):
    pre='datasets/' if repo.startswith('datasets/') else ''
    api='https://huggingface.co/api/'+('' if pre else 'models/')+repo
    rev={'puma':'176f2029e4f66aff4ae39bb6b020408cbc695e2b','assets':'3dc3b798668feb99ac61cc9086d84cbcc3d79186'}[prefix]
    tree=Path(prefix+'.tree'); get(api+'/tree/'+rev+'?recursive=true',tree)
    files=[x for x in json.load(tree.open()) if x['type']=='file' and x['path'] in paths]
    print(repo,rev,[(x['path'],x['size']) for x in files],flush=True)
    for x in sorted(files,key=lambda a:a['size']):
        path=x['path'];p=Path(prefix)/path
        p.parent.mkdir(exist_ok=True,parents=True)

        url='https://huggingface.co/'+repo+'/resolve/'+rev+'/'+path
        tmp=Path(str(p)+'.part2')
        n=x['size']
        if 'lfs' in x:
            h=hashlib.sha256();sha=x['lfs']['oid']
        else:
            h=hashlib.sha1(f'blob {n}\0'.encode());sha=x['oid']
        if p.exists() and p.stat().st_size==n:
            with p.open("rb") as src:
                for buf in iter(lambda:src.read(4<<20),b""):
                    h.update(buf)
            assert h.hexdigest()==sha,path
            continue
        if n<32<<20:
            get(url,tmp);h.update(tmp.read_bytes())
        else:
            step=16<<20
            parts=[(url,Path(str(tmp)+str(i)),i,min(i+step,n)-1) for i in range(0,n,step)]
            with cf.ThreadPoolExecutor(16) as pool:
                list(pool.map(lambda x:get(*x),parts))
            with tmp.open('wb') as out:
                for _,part,*_ in parts:
                    buf=part.read_bytes();out.write(buf);h.update(buf)
        assert h.hexdigest()==sha and tmp.stat().st_size==n,path
        tmp.rename(p)
        if n>=32<<20:
            for _,part,*_ in parts:part.unlink()
        print('verified',p,flush=True)
    assert len(files)==len(paths)
if __name__=='__main__':
    import sys
    if sys.argv[1]=='puma':hf('H-EmbodVis/PUMA','puma',['config.yaml','config.full.yaml','dataset_statistics.json','checkpoints/steps_100000_pytorch_model.pt'])
    if sys.argv[1]=='assets':hf('datasets/TianxingChen/RoboTwin2.0','assets',['embodiments.zip','objects.zip'])
