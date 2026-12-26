"""Synchronize two official RUABench videos by simulation time at 4x."""
from pathlib import Path
import bisect
import json
import sys

import imageio_ffmpeg as ff
from PIL import Image, ImageDraw, ImageFont


class Track:
    def __init__(self, folder):
        d = folder / 'env_0'
        self.result = json.loads((d/'result.json').read_text())
        self.end = self.result['sim_time_s']
        self.times = [json.loads(s)['sim_time_s'] for s in (d/'video/frames.jsonl').read_text().splitlines()]
        assert self.times == sorted(self.times)
        self.video = ff.read_frames(str(d/'video/review.mp4'))
        self.size = next(self.video)['size']
        self.index = -1
        self.actions = []
        for entry in map(json.loads, (folder/'decisions.jsonl').read_text().splitlines()):
            if 'pick' in entry:
                self.actions.append((entry['pick'], '抓前识别  ' + entry['label']))
            elif 'held' in entry:
                decision = entry.get('verified', entry.get('label') if entry['held'] else 'EMPTY')
                method = '模型复核' if 'verified' in entry else '本地检查'
                self.actions.append((entry['t'], f"{method}  {entry['gap']*1000:.2f} mm   {decision}"))

    def frame(self, t):
        index = max(0, bisect.bisect_right(self.times, t+1e-6)-1)
        while self.index < index:
            data = next(self.video, None)
            if data is None:
                break
            self.index += 1
            self.last = data
        return Image.frombytes('RGB', self.size, self.last)


def render(left, right, dest, before=False, fusion=False):
    tracks = [Track(left), Track(right)]
    seed = tracks[0].result['seed']
    assert seed == tracks[1].result['seed']
    fonts = {n: ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc', n, index=2)
             for n in (18, 22, 26)}
    out = ff.write_frames(str(dest), (1344, 704), fps=20, codec='libx264', quality=None,
                          macro_block_size=1, output_params=['-crf','18','-preset','veryfast','-movflags','+faststart'])
    out.send(None)
    labels = ['首版 · 外部相机', '改版 · 腕部相机'] if before else ['离线　Offline','实时　Realtime 1×']
    if fusion:
        labels = ['实时 · 原策略', '实时 · Qwen4 视觉与开度复核']
    for i in range(int(max(v.end for v in tracks)*5)+2):
        t = i/5
        img = Image.new('RGB',(1344,704),'#0c2030')
        draw = ImageDraw.Draw(img)

        def text(x,y,msg,n=22,color='white'):
            draw.text((x,y),msg,fill=color,font=fonts[n],anchor='lm')

        text(24,32,f'C-TR-02     /     Seed {seed}       纸箱 → 右篮     圆筒 → 左篮',26)
        text(1040,32,f'仿真 {t:5.1f} 秒    ·    4× 回放')
        for j,v in enumerate(tracks):
            x = 24+j*656
            color = ['#99c8ff','#6be6ce'][j]
            text(x,84,labels[j],26,color)
            text(x+435,84,f"最终得分   {v.result['task_result']['score']} / 100",22,color)
            img.paste(v.frame(t),(x,114))
            calls = [(s,k) for s,k in v.actions if s <= min(t,v.end)]
            status = '等待目标'
            if calls:
                when, label = calls[-1]
                status = f'{when:.2f} 秒    {label}'
            if t >= v.end:
                status = f'回合结束 · 定格    {v.end:.2f} 秒'
            text(x,623,status)
            m = v.result['task_result']['metrics']
            text(x,667,f"最终结果     提离 {m['extracted_count']}/4      正确入篮 {m['sorted_count']}/4      {v.result['outcome']}",18,color)
        out.send(img.tobytes())
    for _ in range(30):
        out.send(img.tobytes())
    out.close()
    for v in tracks:
        v.video.close()


if __name__ == '__main__':
    render(*map(Path,sys.argv[1:4]),before='--before' in sys.argv, fusion='--fusion' in sys.argv)
