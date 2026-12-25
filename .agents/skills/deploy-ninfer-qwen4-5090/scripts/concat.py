import sys,json,subprocess
from pathlib import Path
import imageio_ffmpeg as ff
p=Path(sys.argv[1])
files=[]
for folder in sys.argv[2:]:
 d=Path(folder)
 a=json.loads((d/'analysis.json').read_text())
 n,s=ff.count_frames_and_secs(str(d/'clip.mp4'))
 assert n>36
 print(a['seed'],n,s)
 if a['outcome']!='success':files.append(str((d/'clip.mp4').resolve()))
if files:
 (p/'list.txt').write_text(''.join("file '"+x+"'\n" for x in files))
 subprocess.run([ff.get_ffmpeg_exe(),'-hide_banner','-loglevel','error','-y','-f','concat','-safe','0','-i',str(p/'list.txt'),'-c','copy','-movflags','+faststart',str(p/'failures.mp4')],check=True)
 print(ff.count_frames_and_secs(str(p/'failures.mp4')))
