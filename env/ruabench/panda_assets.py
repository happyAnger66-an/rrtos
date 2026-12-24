from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from subprocess import run
from pxr import UsdUtils

root = Path('panda').resolve()
base = 'https://omniverse-content-production.s3-us-west-2.amazonaws.com/Assets/Isaac/5.1/Isaac/IsaacLab/Robots/FrankaEmika/'

def fetch(path):
    name = path.relative_to(root).as_posix()
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.is_file():
        tmp = path.with_suffix(path.suffix + '.part')
        run(['curl', '-fsSL', '--retry', '3', '-o', str(tmp), base + name], check=True)
        tmp.rename(path)
    print(name, path.stat().st_size, flush=True)
    if path.suffix not in ('.usd', '.usda', '.usdc'):
        return set()
    return {(path.parent / ref).resolve() for refs in UsdUtils.ExtractExternalReferences(str(path)) for ref in refs if ref != 'OmniPBR.mdl'}

pending = {root / 'panda_instanceable.usd'}
seen = set()
with ThreadPoolExecutor(5) as pool:
    while pending:
        seen.update(pending)
        pending = set().union(*pool.map(fetch, pending)) - seen
