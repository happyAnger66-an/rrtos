"""Resume an initial single-stream ModelScope download. Verify every file."""
import concurrent.futures as cf
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import urllib.request
import time

base = sys.argv[1] == "qbase"
repo = "StarVLA/Qwen3-VL-4B-Instruct-Action" if base else "allenai/Molmo2-8B"
root = Path(sys.argv[1])
root.mkdir(exist_ok=True)
rev = "ead8a7de633607fc1c9b60c934639be52c01e640" if base else "c36b6363d2da8f856b5381ab783f46919c325918"
meta = Path("idxbase.json" if base else "index.json")
if not meta.exists():
    url = f"https://modelscope.cn/api/v1/models/{repo}/repo/files?Revision={rev}"
    with urllib.request.urlopen(url,timeout=60) as res:
        meta.write_bytes(res.read())
index = json.loads(meta.read_text())["Data"]["Files"]
assert any(f["Size"]>10**9 and f["Revision"]==rev for f in index)
assert all(Path(f["Name"]).name == f["Name"] and f["Name"] not in (".", "..") for f in index)


def download(job):
    path, start, end, url = job
    for i in range(6):
        if path.exists() and path.stat().st_size == end-start:
            return
        ret = subprocess.run(["curl", "--connect-timeout", "10", "-fsSL", "--max-time", "80",
                              "-r", f"{start}-{end-1}", "--max-filesize", str(end-start),
                              "-o", str(path), url])
        if ret.returncode == 0 and path.stat().st_size == end-start:
            return
        time.sleep(i)
    raise ValueError(path)


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(4 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


with cf.ThreadPoolExecutor(int(sys.argv[2])) as pool:
    batches = []
    for f in sorted(index, key=lambda x: x["Name"]):
        path = root/f["Name"]
        if path.is_file() and digest(path) == f["Sha256"]:
            continue
        part = Path(str(path)+".part")
        offset = part.stat().st_size if part.exists() else 0
        url = f"https://modelscope.cn/models/{repo}/resolve/{f['Revision']}/{path.name}"
        n = f["Size"]
        blocks = [(Path(str(path)+f".frag{i}"), i, min(n,i+(16<<20)), url)
                  for i in range(offset,n,16<<20)]
        batches.append((path, part, f["Sha256"], blocks, [pool.submit(download, b) for b in blocks]))
    for path, part, sha, blocks, jobs in batches:
        for job in jobs:
            job.result()
        with part.open("ab") as out:
            for p,*_ in blocks:
                out.write(p.read_bytes())
        if digest(part) != sha:
            raise ValueError(path)
        part.replace(path)
        for p,*_ in blocks:
            p.unlink()
        print(path, flush=True)
print("verified")
