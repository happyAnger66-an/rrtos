"""Standalone report from archived screenshots and offline scores."""

import ast, base64, csv, html, io, statistics
from PIL import Image
from geometry import Path, json, gzip, state, read


def rows(name):
    with open(name + ".csv") as f:
        return list(csv.DictReader(f))


def chart(x, cap=1050):
    if not x:
        return "缺少有效输入"
    return f'<div class="bar"><i style="width:{min(100, float(x) * 100 / cap)}%"></i></div><b>{float(x):,.1f}</b>'


def diagram(v):
    actual = ast.literal_eval(v["truth_uv"])
    pred = ast.literal_eval(v["v1"])
    slides = ""
    img = Image.open(state(int(v["seed"]), int(v["ball"])) / "input.png")
    for k, uv in enumerate(actual):
        b = io.BytesIO()
        img.crop((640 * k, 0, 640 * k + 640, 480)).save(b, format="JPEG", quality=93)
        photo = base64.b64encode(b.getvalue()).decode()
        u, y = uv
        mark = ""
        tag = "无有效坐标"
        if v["px" + str(k)]:
            x, z = pred[k]
            mark = f'<path d="M{u} {y} L{x} {z}" stroke="#fd9843" stroke-width="3" stroke-dasharray="7 5"/><circle cx="{x}" cy="{z}" r="12" fill="#f06018" stroke="white" stroke-width="3"/>'
            tag = f"偏差 {float(v['px' + str(k)]):.1f} px"
        slides += f'<div><svg viewBox="0 0 640 480"><image width="640" height="480" href="data:image/jpeg;base64,{photo}"/>{mark}<circle cx="{u}" cy="{y}" r="14" stroke="#00d7a2" stroke-width="5" fill="none"/></svg><small>第 {k + 1} 帧　{tag}</small></div>'
    return slides


def build():
    mapping = read(Path("mapping.json"))
    vrows = rows("vision")
    p = rows("prediction")
    s = rows("scores")
    opts = ""
    panels = ""
    for idx, v in enumerate(vrows):
        i, j = v["seed"], v["ball"]
        key = next(k for k, x in mapping.items() if x == [int(i), int(j)])
        opts += f'<option value="{idx}">Seed {i}　·　第 {j} 球</option>'

        def match(x):
            return x["seed"] == i and x["ball"] == j

        b = next(x for x in p if match(x) and x["horizon"] == "800")
        lines = "".join(
            f'<div class="metric"><span>{label}</span>{chart(val)}</div>'
            for label, val in [
                ("当前 · 直接报 XY", v["s2_mm"]),
                ("当前 · 像素换算", v["g1_mm"]),
                ("+800 ms · 模型预测", b["m1_mm"]),
                ("+800 ms · 像素外推", b["g1_fit"]),
                ("+800 ms · 真值外推", b["reference_fit"]),
            ]
        )
        plans = ""
        raw = ""
        labels = {
            "time": "时间非法",
            "ik": "IK 无解",
            "table": "桌面净空",
            "expired": "首点过期",
            "shape": "格式不符",
            "incomplete:length": "截断",
            "valid": "通过",
        }
        for r in filter(match, s):
            g = r["group"]
            with gzip.open("blind/responses/" + key + "_" + g + ".json.gz") as f:
                obj = json.load(f)
            raw += f"<details><summary>{g}　{r['tokens']} tokens · {r['http_ms']} ms</summary><pre>{html.escape(obj['text'])}</pre></details>"
            if g in "ABCD":
                plans += (
                    "<tr><td>"
                    + g
                    + "</td>"
                    + "".join(
                        "<td>" + html.escape(labels.get(x, x or "—")) + "</td>"
                        for x in [r["status"], r["first_ms"], r["zero"], r["budget"]]
                    )
                    + "</tr>"
                )
        panels += f"""<article {"hidden" if idx else ""}>
        <div class="frames">{diagram(v)}</div>
        <div class="cols"><section><h3>位置误差　/　mm</h3>{lines}
        <small>条长显示至 1,050 mm，右侧为实际值。真值外推只用过去三帧的仿真位置，仅供诊断。</small></section>
        <section><h3>完整轨迹　/　离线预检</h3><table><tr><th>组</th><th>协议</th><th>首点 ms</th><th>零等待</th><th>计入耗时</th></tr>{plans}</table>
        <small>A / B 自由生成，C / D 约束数组。A / C 上限 512，B / D 上限 1024。未通过协议的轨迹不做 IK。</small></section></div>
        <details><summary>展开该窗口 11 份原文</summary>{raw}</details></article>"""
    flow = ""
    for g in "ABCD":
        z = [x for x in s if x["group"] == g]
        nums = [
            sum(x["finish"] == "stop" for x in z),
            sum(x["array9"] == "True" for x in z),
            sum(x["status"] == "valid" for x in z),
            sum(x["budget"] == "pass" for x in z),
        ]
        flow += (
            f"<tr><td>{g}</td>"
            + "".join(f"<td><b>{n}/9</b>　" + "▮" * n + "</td>" for n in nums)
            + "</tr>"
        )
    bands = ""
    for label, field in [
        ("保持真实末点", "reference_hold"),
        ("真实历史位置 → 匀速", "reference_fit"),
        ("模型像素 → 匀速", "g1_fit"),
        ("模型直接预测", "m1_mm"),
    ]:
        vals = [
            statistics.median(
                float(x[field]) for x in p if x["horizon"] == h and x[field]
            )
            for h in ("500", "800")
        ]
        bands += f"<tr><td>{label}</td><td>{7 if field == 'g1_fit' else 9}</td><td>{vals[0]:.1f}</td><td>{vals[1]:.1f}</td></tr>"
    page = """<!DOCTYPE html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Qwen4 · 连续接球能力复盘</title><style>
    *{box-sizing:border-box}body{margin:0;background:#f2f5f7;color:#152e44;font:16px/1.6 system-ui,sans-serif}main{max-width:1190px;margin:auto;padding:28px 20px}h1,h2,h3,p{margin:0 0 10px}h1{font-size:30px}h3{font-size:18px}header,section,.board,details{border-radius:14px;background:white;padding:20px}header{background:#102e42;color:white;padding:24px 28px}header small{color:#79e6cf;letter-spacing:1px}header p{color:#c7dce9;margin:0}.board{margin-top:16px}nav,.cols,.frames,.metric{display:grid;align-items:center;gap:14px}nav{grid-template-columns:auto 1fr auto;margin-bottom:15px}select,button{padding:9px 13px;background:#eff5f7;border:1px solid #c0d1df;border-radius:8px;font:inherit;color:#144769;cursor:pointer}.frames{grid-template-columns:repeat(3,1fr);text-align:center;gap:8px}svg{display:block;width:100%;border-radius:9px}.cols{grid-template-columns:1fr 1fr;align-items:stretch;margin:14px 0}.board section{background:#f4f7fa}small{color:#526c80;font-size:14px}table{width:100%;border-collapse:collapse;white-space:nowrap;font-size:14px}th,td{text-align:left;padding:6px;border-bottom:1px solid #d7e2e7}th{color:#576f81}.metric{grid-template-columns:170px 1fr 75px;font-size:14px;margin:7px 0}.bar{background:#e2eaf0;border-radius:3px;overflow:hidden}i{display:block;background:#2077b6;height:10px}.metric b{text-align:right}summary{cursor:pointer;color:#116954}pre{white-space:pre-wrap;overflow-wrap:anywhere}details{padding:8px}section{overflow:auto}.bottom td{color:#118271}.bottom b{color:#143e5a}footer{color:#466174;padding:10px} @media(max-width:830px){.cols,.frames,nav{grid-template-columns:1fr}main{padding:10px}.board,section{padding:10px}.metric{grid-template-columns:145px 1fr 60px}}
    </style><main><header><small>P0-3.1　 /　 RTX 5090　 ·　 QWEN4 + NINFER　 ·　 99 次离线重放</small>
    <h1>九列数组从 3/9 到 9/9，可执行轨迹仍为 0/9</h1><p>对比 A 与 C。末帧定位无一命中球心半径。以下只评估模型输出，未运行机器人。</p></header>
    <div class="board"><nav><select onchange="pick(+this.value)">OPTIONS</select><div><b style="color:#048469">◎ 真值球心</b>　<b style="color:#cb5416">● 模型 V1</b>　<small>含去除外层包装的诊断坐标</small></div><div><button onclick="move(-1)">上一球</button> <button onclick="move(1)">下一球</button></div></nav>PANELS</div>
    <div class="cols"><section><h3>四组轨迹逐级通过数</h3><table class="bottom"><tr><th>组</th><th>生成结束</th><th>九列结构</th><th>完整契约</th><th>可执行</th></tr>FLOW</table></section>
    <section><h3>运动预测 · 中位误差 / mm</h3><table><tr><th>方法</th><th>样本</th><th>+500 ms</th><th>+800 ms</th></tr>BANDS</table></section></div>
    <footer>建议先独立验证定位与跟踪，再比较通用规划器和 π0.5 动作策略。真实历史位置外推是诊断参考，无法直接部署。九窗来自三个场景，不能推断通用成功率。</footer></main>
    <script>const sel=document.querySelector('select');function pick(n){sel.selectedIndex=n;document.querySelectorAll('article').forEach((x,j)=>x.hidden=j!==n)}function move(k){pick((sel.selectedIndex+k+9)%9)}pick(0)</script></html>"""
    Path("report.html").write_text(
        page.replace("OPTIONS", opts)
        .replace("FLOW", flow)
        .replace("BANDS", bands)
        .replace("PANELS", panels)
    )


if __name__ == "__main__":
    build()
