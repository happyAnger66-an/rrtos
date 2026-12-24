import requests,hashlib,os,time,concurrent.futures,pathlib
p=pathlib.Path('data/Ubuntu.qcow2.zip')
size=12273896463
url='https://modelscope.cn/datasets/xlangai/ubuntu_osworld/resolve/master/'+p.name
step=64*1024*1024
marker=p.with_suffix('.progress')
if not marker.exists():marker.write_text(str(p.stat().st_size)+'\n')
start,*done=map(int,marker.read_text().splitlines())
fd=os.open(p,os.O_RDWR)
def part(a):
 if a in done:return
 b=min(size,a+step)-1
 for k in range(6):
  try:
   with requests.get(url,headers={'Range':f'bytes={a}-{b}'},stream=True,timeout=45) as r:
    assert r.status_code==206 and r.headers['Content-Range']==f'bytes {a}-{b}/{size}',r.status_code
    pos=a
    for buf in r.iter_content(1024*1024):pos+=os.pwrite(fd,buf,pos)
    assert pos==b+1
   with marker.open('a') as out:print(a,file=out)
   return
  except Exception as err:print(a,type(err),str(err)[:60],flush=True);time.sleep(2**k)
 raise RuntimeError(a)
with concurrent.futures.ThreadPoolExecutor(8) as e:list(e.map(part,range(start,size,step)))
os.close(fd)
