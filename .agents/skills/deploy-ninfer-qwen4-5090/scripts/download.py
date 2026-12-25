#!/usr/bin/env python3
import concurrent.futures as cf, shutil, os, subprocess as sp, time
from pathlib import Path
name='qwen4_35b_a3b.ninfer'
url='https://huggingface.co/neroued/Qwen4-35B-A3B-NInfer/resolve/c2c71ee14785204f649d88cf44e292bbbc1ed898/'+name
sha='7bc003cc38e087cd948caba1e297236577c14c076fbd853503aee3589530c072'
size=34205684228
bs=128<<20
def verify(p):
 sp.run(['sha256sum','-c','-'],input=f'{sha}  {p}\n',text=True,check=True)
def fetch(i):
 start=i*bs
 end=min(size,start+bs)-1
 p=Path('parts')/str(i)
 if p.exists() and p.stat().st_size==end-start+1:return
 for j in range(7):
  offset=p.stat().st_size if p.exists() else 0
  tail=p.with_suffix('.tail')
  args=['curl','-fsSL','--connect-timeout','10','--max-time','900','--speed-limit','1024','--speed-time','60','--range',f'{start+offset}-{end}','--max-filesize',str(end-start+1-offset),'-o',str(tail)]
  for k,host in [('HF_ADDR','huggingface.co'),('CAS_ADDR','cas-bridge.xethub.hf.co')]:
   if os.getenv(k):
    ips=os.environ[k].split(',')
    args+=['--resolve',host+':443:'+ips[(i+j)%len(ips)]]
  tail.unlink(missing_ok=True)
  rc=sp.run(args+[url]).returncode
  if tail.exists() and rc in (0,18,28,56) and 0<tail.stat().st_size<=end-start+1-offset:
   with p.open('ab') as f,tail.open('rb') as src:shutil.copyfileobj(src,f)
   tail.unlink()
  if p.exists() and p.stat().st_size==end-start+1:
   print(i,flush=True);return
  time.sleep(2+j)
 raise RuntimeError(i)
if Path(name).exists():verify(name)
else:
 Path('parts').mkdir(exist_ok=True)
 fetch(0)
 with cf.ThreadPoolExecutor(14) as pool:list(pool.map(fetch,sorted(range((size+bs-1)//bs),key=lambda i: -int((Path('parts')/str(i)).exists()))))
 tmp=Path(name+'.partial')
 with tmp.open('wb') as f:
  for i in range((size+bs-1)//bs):f.write((Path('parts')/str(i)).read_bytes())
 verify(tmp)
 tmp.rename(name)
 for i in range((size+bs-1)//bs):(Path('parts')/str(i)).unlink()
