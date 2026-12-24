from pathlib import Path
import re,hashlib,subprocess
s=Path('data/runtime/cua-speedrun/scripts/prepare_osworld_qcow2.sh').read_text()
files=re.findall(r'"\$UBUNTU_SNAPSHOT_POOL/([^"]+)"\s*\\\s*\'([a-f0-9]{64})\'',s)
assert len(files)==7
for path,h in files:
 p=Path('data')/('tool-debs' if 'xdotool' in path else 'ssh-debs')/Path(path).name
 p.parent.mkdir(exist_ok=True)
 if not p.exists() or hashlib.sha256(p.read_bytes()).hexdigest()!=h:
  subprocess.run(['curl','-fsSL','--retry','3','--max-time','180','-o',str(p),'https://snapshot.ubuntu.com/ubuntu/20260501T000000Z/pool/'+path],check=True)
 assert hashlib.sha256(p.read_bytes()).hexdigest()==h
 print('verified',p,flush=True)
