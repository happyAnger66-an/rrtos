"""Side-by-side official video with received observations (simulation-time aligned)."""
from pathlib import Path
import bisect
import json
import sys
from functools import lru_cache

import imageio_ffmpeg as ff
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from measure import read, extract, save

font_path='/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc'
colors=['#b2c7ee','#f9c379','#58e0bb']


@lru_cache(None)
def font(size):
    return ImageFont.truetype(font_path, size, index=2)


def label(draw, pos, text, size=19, fill='white'):
    draw.text(pos,text,font=font(size),fill=fill,anchor="lm")


class Camera:
    def __init__(self, folder, wrist=False):
        d = folder/'env_0/video'
        self.times = [v['sim_time_s'] for v in read(d/('wrist_frames.jsonl' if wrist else 'frames.jsonl'))]
        self.video = ff.read_frames(str(d/('wrist.mp4' if wrist else 'review.mp4')),input_params=['-threads','1'])
        self.size = next(self.video)['size']
        self.index = -1
        self.image = None

    def get(self,t):
        index = max(0,bisect.bisect_right(self.times,t+1e-6)-1)
        assert index>=self.index
        while self.index<index:
            frame=next(self.video)
            self.index+=1
            if self.index==index:
                self.image=Image.frombytes('RGB',self.size,frame)
        return self.image


def samples(folder):
    events = list(read(folder/'streams.jsonl'))
    clock = [(e['monotonic_s'],e['sim_time_s']) for e in read(folder/'env_0/events.jsonl') if e['type']=='state']
    for e in events:
        if e.get('fresh'):
            e['at_sim']=float(np.interp(e['received'], *zip(*clock)))
    return [e for e in events if e.get('fresh')]


def contacts(folder, report, out, received):
    # Only the frames actually received before the close command are eligible.
    camera = Camera(folder,True)
    columns = [1.8, 2.4, 2.9, 3.2, 3.4, 3.5]
    rows = []
    grabs=report['grabs']
    sheet = Image.new('RGB',(6*212,max(1,len(grabs))*190),'#102538')
    draw=ImageDraw.Draw(sheet)
    for j,grab in enumerate(grabs):
        frames = [e for e in received if e['channel']=='observe' and grab['start']<e['capture']
                  and e['at_sim']<grab['start']+3.5]
        row=[]
        for k,offset in enumerate(columns):
            e=next((r for r in reversed(frames) if r['at_sim']<=grab['start']+offset),None)
            if not e:
                continue
            t=e['capture']
            img=camera.get(t)
            assert abs(camera.times[camera.index]-t)<1e-4
            row.append(round(t,3))
            sheet.paste(img.resize((208,156)),(212*k,190*j))
            label(draw,(212*k+4,190*j+172),f"#{j+1}   {t:.2f}s    -{round((grab['start']+3.5-t)*1000)} ms",15)
        rows.append(row)
    sheet.save(out/'approach.jpg',quality=90)
    save(out/'captures.json',rows)
    camera.video.close()


def render(seed, root, out, prefix='obs01'):
    folders=[root/f'{prefix}-{g}-realtime-s{seed}' for g in 'ABC']
    reports=[extract(d,out/g) for d,g in zip(folders,'ABC')]
    assert all(r['seed']==seed for r in reports)
    received=samples(folders[2])
    contacts(folders[2], reports[2],out,received)
    cams=[Camera(d) for d in folders]
    wrist=Camera(folders[2],True)
    video=ff.write_frames(str(out/'compare.mp4'),(1440,800),fps=20,codec='libx264',quality=None,
        output_params=['-threads','4','-preset','veryfast','-crf','21','-movflags','+faststart'])
    video.send(None)
    i=0
    latest={}
    for tick in range(int(max(r['sim_s'] for r in reports)*5)+2):
        t=tick/5
        img=Image.new('RGB',(1440,800),'#0c1c2b')
        draw=ImageDraw.Draw(img)
        label(draw,(16,30),f'C-TR-02    /    Seed {seed}      抓取段内并发观测',25)
        label(draw,(1070,30),f'仿真 {t:5.1f} 秒     ·     4× 同步回放',20)
        for j,r in enumerate(reports):
            x=j*480
            color=colors[j]
            title=['A   原策略入口','B   RPent · 关闭并发读','C   RPent · 开启并发读'][j]
            label(draw,(x+16,79),title,22,color)
            label(draw,(x+337,79),f"最终 {r['score']} 分",19,color)
            img.paste(cams[j].get(min(t,r['sim_s'])).resize((476,357)),(x+2,108))
            status='段外' if t<r['sim_s'] else '结束定格'
            for n,g in enumerate(r['grabs'],1):
                if g['start']<=t<g['end']:
                    k=int(20*(t-g['start'])+1e-5)
                    phase='接近' if k<32 else '下降' if k<70 else '闭合' if k<79 else '提升'
                    status=f"抓取 {n} · {phase}   {k+1}/115"
            label(draw,(x+16,492),status,19,color)
            label(draw,(x+307,492),f"最终入篮 {r['sorted']}/4",18)
        while i<len(received) and received[i]['at_sim']<=t:
            e=received[i]
            latest[e['channel']]=e
            i+=1
        draw.rectangle((2,523,1437,798),fill='#142e40')
        v=latest.get('observe')
        state=latest.get('motion_state')
        if v:
            img.paste(wrist.get(v['capture']).resize((336,252)),(14,534))
            label(draw,(382,562),f"C  最近收到的腕部画面     F{v['frame']}    采集于 {v['capture']:.2f} s",21,colors[2])
        if state:
            label(draw,(382,608),f"关节状态   {state['capture']:.2f} s       夹爪开度   {state['gap']*1000:.1f} mm",20)
        for n,(key,name,color) in enumerate([('observe','视觉','#75c1ff'),('motion_state','状态',colors[2])]):
            y=662+n*43
            label(draw,(382,y),name,18,color)
            draw.rectangle((455,y-10,1395,y+10),fill='#0c1c2b')
            for e in received[max(0,i-150):i]:
                dt=t-e['at_sim']
                if e['channel']==key and 0<=dt<=3:
                    x=1394-round(dt*312)
                    draw.line((x,y-9,x,y+9),fill=color,width=4)
        label(draw,(382,759),'每条竖线对应一次新数据到达，显示最近 3 秒。A / B 段内无并发读取。C 只记录，不改轨迹。',18,'#c0d2df')
        video.send(img.tobytes())
    for _ in range(20):
        video.send(img.tobytes())
    video.close()
    for c in cams+[wrist]:
        c.video.close()


if __name__=='__main__':
    render(int(sys.argv[1]),Path('runs'),Path('obs01/out')/('seed'+sys.argv[1]))
