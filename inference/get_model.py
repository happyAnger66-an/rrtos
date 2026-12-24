import os,hashlib,json,subprocess,concurrent.futures,pathlib
name='Qwen3-VL-8B-Instruct-FP8'
root=pathlib.Path(os.environ['BASE'])/'models'/name
root.mkdir(exist_ok=True)
def fetch(i):
 p=root/i['Name']
 if p.name.startswith('.') or p.suffix=='.md':return
 t=str(p)+'.part'
 if not p.exists():
  if not pathlib.Path(t).exists() or pathlib.Path(t).stat().st_size!=i["Size"]:subprocess.run(['curl','-fsSL','--retry','5','-C','-','-o',t,'https://modelscope.cn/models/Qwen/'+name+'/resolve/master/'+p.name],check=True)
 h=hashlib.sha256()
 with open(p if p.exists() else t,'rb') as f:
  while b:=f.read(4194304):h.update(b)
 if h.hexdigest()!=i['Sha256']: raise ValueError(f'Checksum mismatch: {p}')
 if not p.exists():pathlib.Path(t).rename(p)
 print('verified',p,flush=True)
with concurrent.futures.ThreadPoolExecutor(4) as e:list(e.map(fetch,json.load(pathlib.Path(__file__).with_name('files.json').open())['Data']['Files']))
