"""Render all paired responses in recorded order. No simulator re-execution."""
import json,sys,hashlib
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import imageio_ffmpeg as ff
pairs = iter(map(json.loads,Path('pairs.jsonl').read_text().splitlines()))
fonts = {n:ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc',n,index=2) for n in (21,26,32,36,44)}
out = ff.write_frames('compare.mp4',(1280,720),fps=4,codec='libx264',quality=None,macro_block_size=1,output_params=['-crf','17','-movflags','+faststart'])
out.send(None)
n=0
for s,p in enumerate(sys.argv[1:],1):
    d=Path(p)
    a=json.loads((d/'analysis.json').read_text())
    for c in a['calls']:
        pair=next(pairs)
        n+=1
        path=d/(c['image']+'.png')
        assert (s,c['image'],hashlib.sha256(path.read_bytes()).hexdigest())==(pair['seed'],pair['image'],pair['sha256'])
        img=Image.new('RGB',(1280,720),'#102133')
        g=ImageDraw.Draw(img)
        def txt(x,y,t,size=26,col='white'):
            g.text((x,y),t,font=fonts[size],fill=col,anchor='lm')
        mint='#65ead0'
        grey='#a9c1d7'
        amber='#ffc57e'
        digit=c['match'].split('_')[1]
        target=a['target'].split('_')[1]
        txt(45,52,f'P0-2    /    离线读号对照        Seed {s}     ·     {c["t"]:.2f} s',32)
        txt(1050,52,f'{n:03d} / 524',32,mint)
        pic=Image.open(path).convert('RGB')
        pic.thumbnail((515,435))
        img.paste(pic,(304-pic.width//2,330-pic.height//2))
        txt(45,587,f'候选编号   {digit}      任务目标   {target}',32,mint if digit==target else grey)
        for k,mode in enumerate(('joint','ocr')):
            y=108+245*k
            g.rounded_rectangle((600,y,1230,y+222),18,fill='#1c344b')
            txt(630,y+40,['修改前    读号 + 技能选择','P0-2    只读数字 + 本地匹配'][k],26,grey)
            raw=pair[mode]['text'].strip()
            if k==0:
                try: val=str(json.loads(raw[raw.index('{'):raw.rindex('}')+1])['digit'])
                except Exception: val='?'
            else:val=raw
            txt(630,y+117,{'0':'未读出','?':'格式异常'}.get(val,'读数   '+val),44,mint if val==digit else amber)
            txt(630,y+182,('正确' if val==digit else '无有效读数' if val in ('0','?') else '误读')+f'     ·     {pair[mode]["ms"]:.1f} ms',26)
        txt(45,667,'按采集顺序展示，每秒 4 张。候选编号来自事后位置匹配。两组共用左侧原图，未执行动作。',21,grey)
        out.send(img.tobytes())
assert n==524 and next(pairs,None) is None
out.close()
