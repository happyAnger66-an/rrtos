import pathlib,requests,re,urllib.parse,hashlib
source=pathlib.Path('parallel.py').read_text()
code=source[:source.index('p=pathlib')] +source[source.index('step='):].replace('Executor(8)','Executor(5)').replace('64*1024*1024','8*1024*1024')
name='torch-2.9.0+cpu-cp310-cp310-manylinux_2_28_x86_64.whl'
url='https://download.pytorch.org/whl/cpu/'+name.replace('+','%2B')
html=requests.get('https://download.pytorch.org/whl/cpu/torch/',timeout=30).text
hashes=re.findall(re.escape(name)+r'#sha256=([0-9a-f]{64})',urllib.parse.unquote(html))
assert hashes
p=pathlib.Path('tmp')/name
p.touch(exist_ok=True)
exec(code,dict(p=p,size=184435986,url=url))
assert hashlib.sha256(p.read_bytes()).hexdigest()==hashes[0]
print('verified',p)
