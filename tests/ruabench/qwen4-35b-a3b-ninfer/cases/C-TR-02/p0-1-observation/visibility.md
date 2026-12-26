# TC05 · C 组腕部画面人工复核

每行从下降到发出闭合指令前依次抽取 6 张已到达的腕部画面。V 表示目标轮廓清楚，P 表示边缘局部出画、被夹指遮挡或与邻物难分，X 表示无法辨认。P 仍可辨认目标，不能据此保证抓取间隙足够。末列时间以动作段开始后 70 个控制周期为闭合指令起点。只评价目标可见性，不推断接触结果。

| Seed / 抓次 | 6 帧标记 | 最后可辨采集时刻 | 距闭合指令 | 观察 |
|---|---|---:|---:|---|
| [1 / 1](seed1/approach.jpg) | V V P P P P | 3.60 s | 100 ms | 单筒，边缘清晰 |
| [1 / 2](seed1/approach.jpg) | V V P P P P | 61.95 s | 100 ms | 单箱，右侧有阴影 |
| [1 / 3](seed1/approach.jpg) | V V P P P P | 75.00 s | 100 ms | 纸箱紧邻圆筒，右指间隙小 |
| [1 / 4](seed1/approach.jpg) | V V P P P P | 88.05 s | 100 ms | 单筒，外形清楚 |
| [2 / 1](seed2/approach.jpg) | V V P P P P | 34.70 s | 100 ms | 左侧纸箱与两筒并排 |
| [2 / 2](seed2/approach.jpg) | V V P P P P | 47.75 s | 100 ms | 两筒相邻，右指贴近邻筒 |
| [2 / 3](seed2/approach.jpg) | V V P P P P | 60.80 s | 100 ms | 单筒靠右壁，右侧有阴影 |
| [2 / 4](seed2/approach.jpg) | V V P P P P | 77.50 s | 50 ms | 单箱，右侧阴影 |
| [3 / 1](seed3/approach.jpg) | V V P P P P | 3.60 s | 100 ms | 单筒，轮廓清楚 |
| [3 / 2](seed3/approach.jpg) | V V P P P P | 19.10 s | 50 ms | 两箱并排，右指靠近邻箱 |
| [3 / 3](seed3/approach.jpg) | V V P P P P | 77.50 s | 100 ms | 单筒，外形清楚 |
| [4 / 1](seed4/approach.jpg) | V V P P P P | 3.60 s | 100 ms | 单筒贴右壁，右侧阴影 |
| [4 / 2](seed4/approach.jpg) | V V P P P P | 16.65 s | 100 ms | 再次接近靠壁圆筒 |
| [4 / 3](seed4/approach.jpg) | V V P P P P | 29.70 s | 100 ms | 圆筒与纸箱相邻，右指受遮挡 |
| [5 / 1](seed5/approach.jpg) | V V P P P P | 42.65 s | 100 ms | 单筒靠右壁 |
| [5 / 2](seed5/approach.jpg) | V V P P P P | 73.30 s | 100 ms | 左侧圆筒紧邻纸箱 |
| [5 / 3](seed5/approach.jpg) | V V P P P P | 86.35 s | 100 ms | 两箱紧邻，右指靠近邻箱 |
| [5 / 4](seed5/approach.jpg) | V V P P P P | 99.40 s | 100 ms | 两箱紧邻，左指靠近邻箱 |
