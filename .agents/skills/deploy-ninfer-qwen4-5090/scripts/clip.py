#!/usr/bin/env python3
import json,sys,bisect
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import imageio_ffmpeg as ff
import numpy as np
def rows(p):
 with p.open() as f:
  for line in f:yield json.loads(line)
def clip(p):
 a=json.loads((p/'analysis.json').read_text())
 d=p/'env_0'
 i=a['index']
 states=[(j['sim_time_s'],j['entity_positions']['parcel_'+str(i)]) for j in rows(d/'events.jsonl') if j['type']=='state']
 checks=[j['time'] for j in rows(p/'decisions.jsonl') if 'time' in j]
 print(a['seed'],a['target'],a['window'],a['checks'])
 t0,t1=a['window'] or [0,10]
 start=max(0,t0-2)
 end=min(a['seconds'],max(t1+3,(a['pick'] or 0)+11))
 vi=d/'video'
 times=[j['sim_time_s'] for j in rows(vi/'frames.jsonl')]
 data=ff.read_frames(str(vi/'review.mp4'))
 size=next(data)['size']
 print('size',size)
 samples=[x for x in a['calls'] if start-2<=x['t']<=end]
 frames={}
 for n,t in enumerate(times):
  frame=next(data,None)
  if frame is None or t>end+.2:break
  if t>=start-.2:frames[t]=Image.frombytes('RGB',size,frame)
 data.close()
 ts=sorted(frames)
 def at(t):return frames[ts[max(0,bisect.bisect_right(ts,t+.0001)-1)]]
 # The right panel shows observations available to the original agent. The strip below is post-run truth.
 out=ff.write_frames(str(p/'clip.mp4'),(1080,720),fps=20,codec='libx264',quality=None,macro_block_size=1,output_params=['-crf','18','-movflags','+faststart'])
 out.send(None)
 fonts={n:ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc',n,index=2) for n in (15,17,19,21,24,29)}
 crops={}
 for call in samples:
  pic=Image.open(p/(call['image']+'.png')).convert('RGB')
  pic.thumbnail((265,185))
  crops[call['image']]=pic
 mint='#56e5c1';amber='#ffc87c';silver='#acc3ce'; coral='#ff9587'
 shape,label,side=a['target'].split('_')
 title=('纸箱' if shape=='carton' else '圆筒')+'  /  标签'+('朝前' if side=='front' else '朝后')
 def render(s,finish=False):
  img=Image.new('RGB',(1080,720),'#0b1a26')
  g=ImageDraw.Draw(img)
  def txt(x,y,string,n=19,color='white'):
   g.text((x,y),string,font=fonts[n],fill=color,anchor='lm')
  txt(24,34,'SEED  '+str(a['seed']),21,mint)
  txt(168,34,'目标  '+label+' 号    '+title,24)
  txt(830,35,f'仿真时间   {s:6.2f} s',21,silver)
  img.paste(at(s),(24,74))
  g.rounded_rectangle((682,74,1056,554),12,'#142e40')
  txt(702,106,'最近送检的候选图',19,silver)
  # Display a representative response of the recorded observation step, timestamped by capture.
  calls=[x for x in samples if x['t']<=s+.001]
  if calls:
   c=next((v for v in reversed(calls) if v['t']==calls[-1]['t'] and v['match']==a['target']),calls[-1]); pic=crops[c['image']]
   img.paste(pic,(869-pic.width//2,225-pic.height//2))
   txt(703,347,f"采样 {c['t']:.2f} s   /   HTTP {c['ms']:.1f} ms",17,silver)
   ans=c['answer']
   digit=ans.get('digit') or '未读出'
   txt(703,391,f"读数  {digit}    {ans.get('skill','无动作')}",24,amber)
   txt(703,437,'目标候选' if c['match']==a['target'] else '其他或未匹配的候选',19,mint if c['match']==a['target'] else silver)
  else:
   txt(705,225,'片段内尚无候选送检',21,silver)
  txt(703,491,'策略检查时刻  /  仿真秒',17,silver)
  txt(703,523,'    '.join(f'{x:.2f}' for x in checks if x<=s+.001 and x>=start-2)[-34:] or '—',17)
  y=states[min(len(states)-1,max(0,round(s*20)-1))][1][1]
  inside=-.265<y<.125
  txt(25,592,'目标中心 Y   '+f'{y:+.3f} m',19)
  txt(355,592,'候选区间  −0.265 至 +0.125 m',17,silver)
  txt(820,592,'区间内' if inside else '区间外',21,mint if inside else coral)
  def pos(v):return int(24+1030*min(1,max(0,(v+.48)/.96)))
  g.rounded_rectangle((24,620,1054,632),5,'#304759')
  g.rectangle((pos(-.265),620,pos(.125),632),'#11957e')
  x=pos(y);g.ellipse((x-9,617,x+9,635),fill='#ffffff')
  if finish:
   txt(24,677,f"本轮结束    {a['score']} / 100     "+('已发起抓取' if a['pick'] is not None else '未发起抓取')+'    ·    '+('完成入篮' if a['outcome']=='success' else '未完成入篮'),24,amber)
  else:
   txt(24,677,'复盘数据    目标位置来自仿真记录，未提供给模型。按采样时刻展示识别，同步候选优先显示目标。',17,silver)
  return img
 for s in np.arange(start,end,.05):out.send(render(s).tobytes())
 final=render(end,True)
 for _ in range(36):out.send(final.tobytes())
 out.close()
 render(max(start,min(end,(a['pick'] or t0)+.35))).resize((720,480)).save(p/'preview.jpg',quality=90)
if __name__=='__main__':
 for p in sys.argv[1:]:clip(Path(p))
