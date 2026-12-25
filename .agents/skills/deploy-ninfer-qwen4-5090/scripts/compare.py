import json,sys
from pathlib import Path
import imageio_ffmpeg as ff
from PIL import Image,ImageDraw,ImageFont

def rows(p):
    return [json.loads(l) for l in p.read_text().splitlines()]

class Track:
    def __init__(self,d,wrist):
        name='wrist' if wrist else 'review'
        self.ts=[v['sim_time_s'] for v in rows(d/('wrist_frames.jsonl' if wrist else 'frames.jsonl'))]
        self.source=ff.read_frames(str(d/(name+'.mp4')))
        self.size=next(self.source)['size']
        self.i=-1
    def at(self,t):
        while self.i+1<len(self.ts) and (self.i<0 or self.ts[self.i+1]<=t+1e-6):
            data=next(self.source,None)
            if data is None: break
            self.frame=Image.frombytes('RGB',self.size,data)
            self.i+=1
        return self.frame

class Trial:
    def __init__(self,d):
        self.r=json.loads((d/'env_0/result.json').read_text())
        assert self.r['valid']
        self.end=self.r['sim_time_s']
        self.views=[Track(d/'env_0/video',w) for w in (False,True)]
        events=rows(d/'env_0/policy-events.jsonl')
        self.actions=[(0,'等待首个动作块')]
        for e in events:
            if e['type']=='inference_returned':
                self.actions.append((e['sim_time_s'],f"第 {e['request_id']+1:02d} 次决策   ·   策略耗时 {1000*e['inference_s']:.0f} ms"))
        self.actions.append((self.end,'已结束  ·  '+('成功入篮' if self.r['outcome']=='success' else '未完成')+'  '+str(self.r['task_result']['score'])+' / 100'))
        print(d.name,self.actions[-1],flush=True)

a,b=map(lambda p:Trial(Path(p)),sys.argv[1:3])
backend=sys.argv[3] if len(sys.argv)>3 else 'NInfer'
fonts={n:ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc',n,index=2) for n in (19,22,26)}
out=ff.write_frames(str(Path(sys.argv[2])/'compare.mp4'),(1320,896),fps=20,codec='libx264',macro_block_size=1,output_params=['-crf','17','-movflags','+faststart'],quality=None)
out.send(None)
def frame(t,rate):
    im=Image.new('RGB',(1320,896),'#101b2a')
    pen=ImageDraw.Draw(im)
    def label(x,y,s,n=22,c='white'):
        pen.text((x,y),s,font=fonts[n],fill=c,anchor='lm')
    label(16,30,f'C-TR-01    /    5 号包裹入篮   ·   {backend}  Qwen4   /   Panda',26)
    label(942,30,f'仿真时间   {t:06.2f} s     |     {rate}× 回放',22,'#cfdeee')
    for x,trial,title,col in [(16,a,'离线    推理期间暂停仿真','#67dcce'),(664,b,'实时    推理期间传送带继续运行','#ffbf73')]:
        label(x,80,title,22,col)
        label(x+491,80,f'{min(t,trial.end):.2f} s',22,col)
        im.paste(trial.views[0].at(t),(x,106))
        im.paste(trial.views[1].at(t).crop((0,128,640,352)),(x,592))
        pen.rectangle((x,592,x+86,626),fill='#15253a')
        label(x+5,608,'腕部相机',19)
        label(x+8,850,[s for u,s in trial.actions if u<=t+1e-6][-1],22,col)
        pen.rectangle((x,880,x+int(639*min(t/trial.end,1)),883),fill=col)
    return im.tobytes()
end=max(a.end,b.end)
t=0
while t<end:
    rate=5 if t<45 or t>=75 else 1
    out.send(frame(t,rate))
    t=round(t+rate/20,4)
last=frame(end,1)
for _ in range(50):out.send(last)
out.close()
