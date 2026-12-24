import json,pathlib,concurrent.futures
source=pathlib.Path('parallel.py').read_text()
code=source[:source.index('p=pathlib')] +source[source.index('step='):].replace('Executor(8)','Executor(4)')
def run(i):
 name=i['Name']
 p=pathlib.Path('models/Qwen3-VL-8B-Instruct-FP8')/name
 if p.exists():return
 exec(code,dict(p=pathlib.Path(str(p)+'.part'),size=i['Size'],url='https://modelscope.cn/models/Qwen/Qwen3-VL-8B-Instruct-FP8/resolve/master/'+name))
with concurrent.futures.ThreadPoolExecutor(2) as e:list(e.map(run,[i for i in json.load(open('models/files.json'))['Data']['Files'] if i['Name'].endswith('.safetensors')]))
