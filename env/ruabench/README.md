# RUABench · 5090 机器人仿真

运行目录为 /home/ubuntu/zhangxiaoan/ruabench。和桌面评测分别使用 Python 环境。上游 [RUABench 安装说明](https://ruabench.github.io/docs/installation.html) 和 [场景资产](https://huggingface.co/datasets/RLinf/RUABench/tree/main/asset)。

## 已有主机

```bash
ssh gpu5090
cd /home/ubuntu/zhangxiaoan/ruabench
./panda.sh     # 独立控制与相机验证，输出 frame.png
./assets.sh    # 获取官方场景，可选 --use-mirror
./smoke.sh     # C-TR-01 五步检查，缺资产时返回 2
```

已有官方资源时可设置 RUABENCH_USD_ASSETS 指向包含 ASSET_VERSION.json 的绝对路径，跳过下载。用 Bash 执行 source env.sh 和 source src/.venv-isaac/bin/activate 后可以运行 python -m ruabench list。

## 验证范围

- Ubuntu 22.04、RTX 5090、580.142、Python 3.11、Torch 2.7.0+cu128、Isaac Sim 5.1.0、Isaac Lab v2.3.2。安装器固定的 Starlette 0.45.3 与 Isaac Lab 要求的 0.49.1、NumPy 1.26.0 与 cmeel-boost 要求的 >=2.0 存在冲突。未强制升级。
- 5 个原生模块通过导入检查，独立 .check 环境中上游 29 项测试通过。任务列表 73 行。官方资源下载受阻，未运行正式任务或模型策略。
- 独立 Panda 测试使用 NVIDIA 的 USD、RUABench 的关节名称和初始角度。在 Isaac Sim 中命令首关节转到 0.35 rad，75 步后实测 0.3495 rad，方块质心高度从 0.8 m 下降至 0.15 m。[相机输出](panda-5090.png)为 640×480。该测试没有抓取、策略推理或评分。

## 新机

将本目录的脚本复制到独立运行目录。需要 Python、uv、git、curl、g++、兼容的 NVIDIA Vulkan 驱动和可用显存。仅当驱动为 580.142 且图形库缺失时使用 ./graphics-580.sh 补齐当前目录下的用户态库。阅读并同意 NVIDIA Isaac Sim 许可后运行 ACCEPT_EULA=Y ./install.sh，再执行上面的验证命令。安装脚本固定上游提交。首次相机启动可能需要编译着色器。
