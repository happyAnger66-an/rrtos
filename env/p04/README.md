# P0-4 单卡复现实验

本次工作目录为 5090 上的 `/home/ubuntu/zhangxiaoan/ruabench/p04`。所有模型和场景直接在这台机器下载。以下命令依赖同目录上一级已经部署的 RUABench、Isaac 环境、图形驱动和 env.sh。不要在开发机拉模型。只在独立的 staging 目录运行。

## 代码与依赖

从仓库根目录将以下文件平铺到同一个 staging 目录。

```bash
scp env/p04/*.{sh,py} env/domino/*.{sh,py} env/ruabench/molmo.sh \
  agent/ruabench/{grasp,sort_parcels,molmo_agent,molmo_point}.py \
  inference/ruabench/molmo_server.py inference/domino/puma_server.py \
  tests/{domino/puma,ruabench/molmo2-8b}/cases/multi-task/p0-4/test_*.py \
  ubuntu@10.0.4.92:/home/ubuntu/zhangxiaoan/ruabench/p04/
```

本次复用 Isaac Python 3.11.14 的 torch 2.7.0+cu128、torchvision 0.22、NumPy 1.26、SciPy 1.15、OpenCV 4.11、Warp 1.20.1。两套独立 venv 的 site-packages 下各用一个 .pth 引入这批包。模型进程使用 pumaenv，DOMINO 使用 dominoenv，RUABench 仍使用原 Isaac 环境。额外依赖安装到独立目录，避免替换共享环境。

```bash
source ../env.sh
for v in dominoenv pumaenv; do
  uv venv --python 3.11 "$v"
  echo "$RUA_HOME/src/.venv-isaac/lib/python3.11/site-packages" > "$v/lib/python3.11/site-packages/shared.pth"
done
uv pip install --python pumaenv/bin/python --no-deps transformers==4.57.1 accelerate==1.5.2 \
  diffusers==0.35.1 huggingface-hub==0.36.0 json-numpy==2.1.1 msgpack==1.1.2 omegaconf==2.3.0 \
  peft==0.17.1 rich==14.2.0 safetensors==0.8.0 timm==1.0.22 websockets==15.0.1
uv pip install --python dominoenv/bin/python --target fast --no-deps sapien==3.0.0b1 \
  mplib==0.2.1 transforms3d pyglet\<2 termcolor h5py websockets==15.0.1 msgpack json_numpy imageio-ffmpeg av
uv pip install --python dominoenv/bin/python --target setup --no-deps \
  toppra==0.6.11 packaging ninja pycollada yourdfpy zarr==2.18.7
```

## 资产和版本

```bash
python3 modelscope_files.py molmo 6 >dl.log
python3 modelscope_files.py qbase 4 >getbase.log
python3 hf_files.py puma
python3 hf_files.py assets
```

清单固定 ModelScope 权重版本及 Hugging Face 版本。已下载文件必须通过 SHA-256 或 Git blob 校验。网络不稳定时可保留已完成的分块后重试。本次连接 HF 官方域名时使用可达的官方 CDN 地址解析，保留 TLS 和文件哈希验证。不要复用过期的签名 URL。Molmo2 使用权重库自带的自定义模型代码。

用 [DOMINO 固定版本](https://github.com/H-EmbodVis/DOMINO/tree/9c94f2d3a700fff3b65f041df4038d497139ed1f) 解压至 DOMINO。用 [cuRobo v0.7.8](https://github.com/NVlabs/curobo/tree/v0.7.8) 解压至 curobo。本机没有系统 nvcc，使用 NVIDIA 12.8.1 redist 的 cuda_nvcc、cuda_cudart、cuda_cccl，按 redistrib_12.8.1.json 核对 SHA-256 后合并到 cuda，lib64 指向 lib。保留官方安装脚本对 SAPIEN、mplib 的两处适配，仅作用于 fast 目录。PUMA 首次加载还会由 torch.hub 获取 DINOv2 ViT-B/14。

```bash
sed -i -E 's/("r")(\))( as)/\1, encoding="utf-8") as/g' fast/sapien/wrapper/urdf_loader.py
sed -i -E 's/(if np.linalg.norm\(delta_twist\) < 1e-4 )(or collide )(or not within_joint_limit:)/\1\3/g' fast/mplib/planner.py
source domenv.sh
# Warp 1.20.1 exports device_from_torch at module scope.
sed -i 's/wp.torch.device_from_torch(/wp.device_from_torch(/' curobo/src/curobo/geom/sdf/world_mesh.py
(cd curobo && python setup.py build_ext --inplace)
unzip -qo assets/embodiments.zip -d DOMINO/assets
unzip -qo assets/objects.zip -d DOMINO/assets
(cd DOMINO && python script/update_embodiment_config_path.py)
mkdir -p DOMINO/policy/PUMA/playground/Pretrained_models
ln -s "$PWD/qbase" DOMINO/policy/PUMA/playground/Pretrained_models/Qwen3-VL-4B-Instruct-Action
python prepare_domino.py
```

只运行 RGB 评测。延迟导入仅用于点云导出的 Open3D，未用 PyTorch3D 采样。推理进程开启 P04_PREDICT_ONLY，略过训练标签生成器 GroundingDINO 和 SAM2 的构造。不要将该选项用于训练。保留官方 predict_action、DINOv2、世界查询、动作反归一化、严格权重加载和原评测循环。

## 调度与复核

```bash
../src/.venv-isaac/bin/python test_point.py
python test_clock.py
HANDOVER=1 WARMUP=/path/to/real/parcel.png bash molmo.sh m01
HANDOVER=1 bash run_puma.sh p02
PYTHONPATH=$PWD/fast ../src/.venv-isaac/bin/python export_pairs.py mresults m01
PYTHONPATH=$PWD/fast ../src/.venv-isaac/bin/python export_pairs.py presults p02
PYTHONPATH=$PWD/fast ../src/.venv-isaac/bin/python audit.py mresults m01
PYTHONPATH=$PWD/fast ../src/.venv-isaac/bin/python audit.py presults p02
PYTHONPATH=$PWD/fast ../src/.venv-isaac/bin/python highlights.py
```

逐组独占 GPU。HANDOVER=1 仅允许临停本项目的 rrtos-ninfer-qwen4，退出时按原状态恢复并检查 18784 端口。正式输出使用新目录。DOMINO 按场景复用 frozen 清单。导出脚本只收有效回合，拒绝同场景同模式同种子重复计数，追加重试目录时只传入互补的记录。原始帧保留在主机，配对视频按仿真时间对齐，较早结束的一侧保持末帧。
