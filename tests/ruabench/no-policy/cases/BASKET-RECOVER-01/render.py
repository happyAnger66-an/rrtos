"""Reconstruct the last frame available to each client from the official recordings."""
import json
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

import imageio_ffmpeg as ff
from PIL import Image, ImageDraw, ImageFont
from report import analyze

ROOT = Path('ball01/results')
WHITE, MUTED, GREEN, BLUE = '#eff6ff', '#adbed0', '#62efd2', '#9fc3ff'


@lru_cache(None)
def font(size):
    return ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc', size, index=2)


def track(seed, group, prefix):
    info, images, _ = analyze(ROOT, seed, group)
    folder = Path(f'runs/{prefix}-{group}{seed}/env_0/video')
    frames = [json.loads(line) for line in (folder/'frames.jsonl').read_text().splitlines()]
    ids = {v['frame'] for v in images}
    shots = {}
    reader = ff.read_frames(str(folder/'review.mp4'))
    size = next(reader)['size']
    assert size == (640, 480)
    for i, raw in enumerate(reader):
        row = frames[i]
        assert row['frame'] == i
        if row.get('frame_id') in ids:
            shots[row['frame_id']] = Image.frombytes('RGB', size, raw).crop((0, 120, 640, 460))
    assert ids == shots.keys()
    return info, images, shots


def render(seed, prefix):
    tracks = [track(seed, g, prefix) for g in 'BC']
    duration = max(tr[0]['duration'] for tr in tracks)
    path = ROOT / f'seed{seed}' / 'compare.mp4'
    writer = ff.write_frames(str(path), (1344, 720), fps=20, codec='libx264', quality=None,
                             output_params=['-threads', '4', '-preset', 'veryfast', '-crf', '19',
                                            '-movflags', '+faststart'])
    writer.send(None)
    for tick in range(round(duration * 20) + 1):
        t = tick / 20
        canvas = Image.new('RGB', (1344, 720), '#0e1b2b')
        draw = ImageDraw.Draw(canvas)

        def label(x, y, s, color=WHITE, sz=22):
            draw.text((x, y), s, fill=color, font=font(sz), anchor='lm')

        label(24, 38, f'连续接球    /    Seed {seed}      同一动作段内，客户端看到了什么？', WHITE, 29)
        label(1080, 38, f'仿真  {t:05.2f} s    ·    1×', GREEN, 24)
        for n, (info, images, shots) in enumerate(tracks):
            x = 24 + 656*n
            color = (BLUE, GREEN)[n]
            draw.rounded_rectangle((x, 80, x+639, 548), 12, fill='#1c3046')
            label(x+14, 110, ('改前   /   段边界取图', '改后   /   并发取图')[n], color, 25)
            seen = [v for v in images if v['at'] <= t]
            if seen:
                v = seen[-1]
                canvas.paste(shots[v['frame']], (x, 140))
                label(x+402, 110, f"画面采集于  {v['capture']:05.2f} s", MUTED, 20)
            else:
                label(x+230, 305, '等待首帧', MUTED)
            for j, ball in enumerate(info['balls']):
                start, end = ball['start'], ball['end']
                count = len({v['frame'] for v in seen if start <= v['capture'] <= v['at'] < end})
                val = f'{count} 帧' if t >= start else '—'
                label(x+16+210*j, 512, f'第 {j+1} 球   {val}', color if start<=t<end else WHITE, 20)
            y = 577+n*34
            label(24, y, ('段边界', '并发')[n], color, 18)
            axis = lambda sec: 126 + round(1188*sec/duration)
            draw.line((126,y,1314,y), fill='#45596b', width=2)
            for ball in info['balls']:
                draw.rectangle((axis(ball['start']),y-10,axis(ball['end']),y+10), fill='#385364')
            for v in seen:
                u = axis(v['at'])
                draw.line((u,y-8,u,y+8), fill=color, width=2)
            draw.line((axis(t),y-15,axis(t),y+15), fill=WHITE, width=3)
        label(24, 653, '色带为球在场的统计窗口，短线为收帧时刻。两侧均保留最近收到的画面。', MUTED, 20)
        label(24, 692, '观测专项   /   机械臂保持原位，未运行接球策略。两组实际接球均为 0，任务得分均为 0。', WHITE, 21)
        writer.send(canvas.tobytes())
        if tick == 300:
            canvas.save(path.with_name('preview.jpg'), quality=94)
    writer.close()
    subprocess.run([ff.get_ffmpeg_exe(), '-v', 'error', '-xerror', '-i', str(path),
                    '-f', 'null', '-'], check=True)
    print(path, path.stat().st_size, flush=True)


if __name__ == '__main__':
    for item in sys.argv[2:]:
        render(int(item), sys.argv[1])
