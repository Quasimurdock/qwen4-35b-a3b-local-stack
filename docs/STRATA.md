# Qwen4-35B-A3B on Strata：调优配置与运行说明

## 1. 安装与目录

| 项目 | 位置 / 值 |
| :--- | :--- |
| Strata terminal | `<LOCALAPPDATA>\Strata\terminal\0.1.78`（`current` 为软链） |
| q4_lite engine 组件 | `<LOCALAPPDATA>\Strata\components\shapes\q4_lite\engine\strata.exe`（组件版本 0.1.77） |
| 视觉编码器 | 同目录 `strata-vision.exe` |
| Python / strata.py | `...\terminal\current\python\python.exe`、`...\terminal\current\strata.py` |
| 模型根目录 | `<STACK_ROOT>\Qwen4` |
| **当前日常 profile** | `<STACK_ROOT>\Qwen4\strata\profile-131072-dflash2-kvres20480.json` |
| 引擎日志 | `<STACK_ROOT>\Qwen4\strata\strata-131072-kvres20480.engine.log` |

> 路径中的 `<STACK_ROOT>` 表示模型与服务所在的根目录，`<LOCALAPPDATA>` 表示当前用户的本地应用数据目录；使用前请替换为实际值。

模型文件、大小和 SHA-256 见 [`../configs/models/manifest.json`](../configs/models/manifest.json) 与 [`../checksums.sha256`](../checksums.sha256)。

## 2. 当前日常配置（128K + kv-resident + vision）

文件：[`../configs/strata/profile-131072-dflash2-kvres20480.json`](../configs/strata/profile-131072-dflash2-kvres20480.json)

### 2.1 顶层字段

| 字段 | 值 | 说明 |
| :--- | :--- | :--- |
| `model_name` / `display_name` | `qwen4-35b-a3b-pi-agent-v4-Standard-Q4K-Mixed` | Bifrost 路由目标名 |
| `arch` | `qwen4exp` | Qwen4 MoE 架构 |
| `effort` / `thinking` | `high` / `on` | 默认思考模式 |
| `reasoning_budget_tokens` | `65536` | 启动日志显示实际将 thinking 限制到 `max_tokens` 的 49,152（当 max_tokens=65536 时）给最终回答留空间 |
| `port` / `host` | `8081` / `127.0.0.1` | 仅本地回环监听 |
| `gpu` | `0` | 使用 RTX 4060 Laptop |
| `tokenizer` | `<STACK_ROOT>\Qwen4\strata\pack\tokenizer` | 来自 pack |

### 2.2 引擎参数

| 参数 | 值 | 作用 / 日志依据 |
| :--- | :--- | :--- |
| `--pack` | `<STACK_ROOT>\Qwen4\strata\pack` | 原生 pack（dense weights + tokenizer + expert 索引） |
| `--native` | `<STACK_ROOT>\Qwen4\strata\trunk40.gguf` | 由主 GGUF 原位拆分的 trunk |
| `--ple-gguf` / `--ple-io` | `Qwen4-35B-A3B-PLE-Q4.gguf` / `direct` | PLE 表 160,003,086 行；direct 读取 |
| `--expert-profile` | `...\0.1.78\data\qwen4_strp_ranks.bin` | 10240 ranked pairs |
| `--expert-cache` / `--expert-cache-per-layer` | `auto` / 开 | 根据启动时可用 VRAM 自动决定槽位数；本轮 920 slots，基准轮 960 slots，空闲多时曾 1200 slots |
| `--resident-experts` | 开 | 约 15.1–15.2 GiB 专家固定在 page-locked RAM |
| `--pool-affinity` | `p-cores` | 7 个 pool worker 绑 P-core；host 线程在 logical CPU 0 |
| `--kv` | `int8` | 量化 KV cache |
| `--kv-resident` | `20480` | 每 QSA 层 131,072 个 cells 中 20,480 个在 VRAM；其余 K/V 占 1.29 GiB pinned RAM |
| `--max-context` | `131072` | 128K 上下文上限（并非每次都填满；长测达到 116K 输入） |
| `--prompt-cache` / `--prompt-cache-every` | `1` / `0` | 只保留 1 个对话检查点；前缀复用实测有效 |
| `--conversation-cache-mib` | `0` | 关闭额外多对话缓存，省 RAM/VRAM |
| `--prefill` | `auto` | 8 GB 卡自动选择预填充策略；当前为 chunk 3072、8-slot ring、CPU share on |
| `--vision` | 开 | 启用图片输入；配合下方 `vision` 配置块 |
| `--mtp` | `<STACK_ROOT>\Qwen4\strata\mtp-rt-iq4nl` | 提供 `draft_vocab.bin` 等；`--draft-fallback none` 下不加载 MTP 层 |
| `--draft` | `dflash2` | DFlash2 投机解码 |
| `--draft-model` | `qwen4-dflash2.q4_0-selq4.pack` | DFlash2 drafter pack |
| `--draft-tap` / `--draft-fallback` | `block-input` / `none` | 不退回 MTP |
| `--spec` / `--spec-min-p` | `6` / `0.5` | 草稿窗口最高 8 tokens；日志显示实际接受率随内容变化（示例 908/1502、1174/1944、1228/1318） |

### 2.3 视觉配置块

```json
"vision": {
    "exe": "<LOCALAPPDATA>\\Strata\\components\\shapes\\q4_lite\\engine\\strata-vision.exe",
    "mmproj": "<STACK_ROOT>\\Qwen4\\models\\mmproj-BF16.gguf",
    "model": "<STACK_ROOT>\\Qwen4\\strata\\trunk40.gguf",
    "gpu": false,
    "max_tokens": 300,
    "threads": 12
}
```

- `gpu: false`：视觉编码在 CPU 上运行，避免占用 8 GB VRAM 里已经紧张的专家缓存；`threads: 12`（24 逻辑线程的一半，上限 16）。`max_tokens: 300` 是图片 token 预算；需要看清密集截图文字时可提高，但 CPU 编码会变慢。
- `/health` 现在返回 `\"images\": true`；引擎日志在带图请求上会打印 `layer-major off for this prompt: an image prompt`。
- 验证记录（2026-12-20）：直接请求 Strata 发 256×256 红圆 PNG，返回“红色，圆形。”；OpenBot 向 Qwen4 智能体发送同一图片，返回“红色圆形。”，不再出现 “model does not support images”。

## 3. Profile 变体与差异

| Profile | max context | kv-resident | vision | 实测 / 启动备注 |
| :--- | ---: | :--- | :--- | :--- |
| `profile-65536-dflash2.json` | 65536 | 无 | 无 | 840 expert slots / 1.27 GiB；短任务基准最快（86.7 / 113.6 / 109.5 / 77.0 tok/s） |
| `profile-131072-dflash2.json` | 131072 | 无 | 无 | 160 expert slots / 0.24 GiB，VRAM 只剩 485 MiB，仅存档基线 |
| `profile-131072-dflash2-kvres20480.json` | 131072 | 20480 | 有（CPU） | 日常使用；960 slots（基准）/ 920 slots（当前）；峰值 VRAM 约 7.18 GiB；解码约 70–102 tok/s 短任务 |

> 为什么 128K 必须加 `--kv-resident 20480`：不加时引擎日志显示 `expert cache 160 slots, 0.24 GiB`，大量专家无法留在 GPU；加上后把 KV 的常驻部分限制在 20,480 cells/层，腾出的 VRAM 让专家缓存回到约 900–960 slots，同时剩余 KV 仅占 1.29 GiB pinned RAM。

## 4. 启动、停止与访问

Probe 页面“启动 Qwen4”执行：

```text
<QWEN4_PYTHON> <QWEN4_STRATA_PY> serve \
  --profile <STACK_ROOT>\Qwen4\strata\profile-131072-dflash2-kvres20480.json \
  --host 127.0.0.1 --port 8081 --parallel 1
```

也可以运行 [`../scripts/start-strata.ps1`](../scripts/start-strata.ps1)：脚本会读取仓库中的 profile，把 `<STACK_ROOT>`、`<LOCALAPPDATA>` 替换为 `-StackRoot`（默认是仓库上一级目录）和当前用户目录，写入临时文件后再启动。

- **访问**：OpenAI 兼容接口 `http://127.0.0.1:8081/v1`；Web UI `http://127.0.0.1:8081/`；`/health`、`/metrics`。
- **Tailscale**：`https://<TAILNET_HOST>:8444/` 经 Tailscale Serve 映射到 8081。必须设置 `STRATA_ALLOWED_HOSTS=<TAILNET_HOST>`（已写入 Probe `.env.local` 的 `QWEN4_ENV_JSON`，也会随 Probe 启动注入），否则 Strata 的 DNS rebinding 保护会返回 403。
- **启动耗时**：Probe 管理下冷启动约 12–20 秒（模型加载 + pinned 补全 7–8 秒）；启动过程中 Windows 可能短暂卡顿，日志会提示 1–3 分钟正常。
- **停止**：在 Probe 右上角操作或确认菜单里停止；会中断正在处理的请求，Probe 会核对监听 8081 的 PID 及命令行中的 trunk/profile 标记，只结束该进程树。

## 5. 启动日志关键行（最近一次）

```text
strata generate: KV streaming: 20480 of 131072 cells per QSA layer in VRAM, the K/V in 1.29 GiB of pinned RAM
strata generate: hybrid CPU detected (8 P-cores / 16 threads, 8 E-cores), pool workers: 7, affinity: p-cores
strata generate: expert cache 920 slots, 1.39 GiB of VRAM
strata generate: mapped pinned cache complement ready: resident 15.21 GiB, pinned 15.21 GiB in 8 s
strata generate: resident RAM mode: 15.21 GiB of experts in RAM (page-locked), 920 in the GPU cache; adaptive swaps exchange them with the GPU cache (no file reads)
strata serve: DFlash2 drafter on (...); windows up to 8 tokens; no MTP layer is loaded (--draft-fallback none)
strata serve: 1014 MiB of VRAM free with everything loaded
```

## 6. 故障排查

| 现象 | 处理 |
| :--- | :--- |
| Tailscale 8444 打开 Strata 返回 403 JSON，提示 Host is not allowed | 启动时没有设置 `STRATA_ALLOWED_HOSTS`。在 `<STACK_ROOT>\qwen4-probe\.env.local` 里保持 `QWEN4_ENV_JSON={"STRATA_ALLOWED_HOSTS":"<TAILNET_HOST>"}`，重启 Probe 后从页面重启 Qwen4。 |
| 启动失败 / 端口 8081 被占用 | 先停止残留 Qwen4（Probe 停止按钮或确认 8081 监听进程），再启动；不要直接重复拉起。 |
| 解码突然变慢到个位数 tok/s | 看引擎日志中的剩余 VRAM 是否低于 1024 MiB；关掉占显存的程序，或在 args 中加 `--vram-reserve-mib 1024` / 降低上下文。 |
| 页面显示 Qwen4 运行中但 Bifrost 不可用 | Bifrost 是独立进程，可能单独离线；看 `http://127.0.0.1:8080/health`，并在 Probe 链路卡查看 Bifrost 状态。 |
| 图片报“不支持” | 确认 `/health` 中 `"images": true`、profile 含 `--vision` 与 `vision` 块、`mmproj-BF16.gguf` 存在，并且 OpenBot 自定义供应商模型的 `inputs` 含 `"image"`。 |
