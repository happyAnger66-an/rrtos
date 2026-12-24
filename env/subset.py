from pathlib import Path
import hashlib,sys,yaml
root=Path("data/runtime/cua-speedrun").resolve()
sys.path.insert(0,str(root/'scripts'))
from build_osworld_subset import materialize
source=root/'benchmarks/osworld-50/benchmark-source.yaml'
if not Path('osworld-50/manifest.yaml').exists():materialize(source,Path('osworld-50'))
spec=yaml.safe_load(source.read_text())
tasks=[i for i in spec['tasks'] if i['id'].startswith('osworld_os_b6781586')]
assert len(tasks)==1 and len(spec['tasks'])==50
spec.update(name='osworld-smoke',description='One offline UTC timezone task from OSWorld-50',tasks=tasks,selection=dict(method='manual',selected_task_count=1,task_ids_sha256=hashlib.sha256((tasks[0]['id']+'\n').encode()).hexdigest()))
dst=root/'benchmarks/osworld-smoke/benchmark-source.yaml'
dst.parent.mkdir(exist_ok=True)
dst.write_text(yaml.safe_dump(spec,sort_keys=False))
if not Path('smoke/manifest.yaml').exists():materialize(dst,Path('smoke'))
# Pinned xlangai Ubuntu image launches /home/user/server/main.py via osworld.service.
for name in ['smoke','osworld-50']:
 p=Path(name)/'environment/env.json'
 raw=p.read_text()
 p.write_text(raw.replace('restart osworld_server.service','restart osworld.service'))
 m=Path(name)/'manifest.yaml'
 v=yaml.safe_load(m.read_text())
 v['version']='0.1.1'
 v['name']='osworld-smoke' if name=='smoke' else 'osworld-50-local'
 m.write_text(yaml.safe_dump(v,sort_keys=False))
