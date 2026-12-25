"""Side-by-side review of the same seeds, in simulation time."""
from pathlib import Path
import json
from PIL import Image, ImageDraw, ImageFont
import imageio_ffmpeg as ff

base = Path(__file__).resolve().parent
font = ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc',30,index=2)
video = ff.write_frames(str(base/'compare.mp4'),(2160,800),fps=20,codec='libx264',quality=None,
                        macro_block_size=1,output_params=['-crf','18','-preset','veryfast','-movflags','+faststart'])
video.send(None)
at = 0
for s in range(1,6):
    canvas = Image.new('RGB',(2160,800),'#0b1a26')
    draw = ImageDraw.Draw(canvas)
    streams = []
    starts = []
    print(s,at/20,flush=True)
    for j,folder in enumerate([base.parent/'series-g4Cprz',base]):
        run = Path((folder/f'{s}.log').read_text().splitlines()[0])
        a = json.loads((run/'analysis.json').read_text())
        starts.append(max(0,a['window'][0]-2))
        stream = ff.read_frames(str(run/'clip.mp4'))
        meta = next(stream)
        assert meta['size']==(1080,720) and meta['fps']==20
        streams.append(stream)
        title = ['P0-1    模型读号并选择技能','P0-2    模型读号 · 本地匹配'][j]
        draw.text((1080*j+24,38),title,font=font,fill=['#ffbd86','#56e5c1'][j],anchor='lm')
        draw.text((1080*j+1050,38),f"官方得分    {a['score']} / 100",font=font,fill='white',anchor='rm')
    assert abs(starts[0]-starts[1])<.001
    while True:
        frames=[next(r,None) for r in streams]
        if all(f is None for f in frames): break
        for j,f in enumerate(frames):
            if f is not None:
                canvas.paste(Image.frombytes('RGB',(1080,720),f),(1080*j,80))
            else:
                draw.rectangle((1080*j+750,80,1080*j+1079,149),fill='#0b1a26')
                draw.text((1080*j+1050,115),'片段结束 · 定格',font=font,fill='white',anchor='rm')
        draw.line((1079,0,1079,799),fill='#547284',width=2)
        video.send(canvas.tobytes())
        at+=1
video.close()
print('seconds',at/20)
