# Qwen4-35B-A3B 本地推理栈（RTX 4060 Laptop 8 GB / 48 GB RAM）

**Qwen4-35B-A3B Pi-Agent v4-Standard Q4K-Mixed + Strata + DFlash2 + 视觉输入 + Bifrost + Poseidon Probe** 的个人可复现配置仓库。

> 本仓库只保存**配置、调优说明、硬件记录和性能数据**，不提交模型权重、密钥、数据库和运行日志。  
> 组织方式参考上游仓库 [`YanYunCY/qwen4-ultra-pi-agent`](https://github.com/YanYunCY/qwen4-ultra-pi-agent) 的 `README + docs/ + configs/ + bench/` 结构，并补充实际使用的 Bifrost 网关和 Probe 控制台。

---

## 一句话概览

| 项目 | 配置 |
| :--- | :--- |
| 机器 | Windows 11 Pro 笔记本（x64，版本 10.0.26100） |
| CPU | Intel Core i7-14650HX，16 核 / 24 线程（8 P-core + 16 线程，8 E-core） |
| 内存 | **48 GB DDR5-5600**（2 × 24 GB，双通道） |
| 显卡 | **NVIDIA GeForce RTX 4060 Laptop GPU 8 GB**，驱动 621.47（32.0.16.2147，CUDA 13.5） |
| 模型 | `Qwen4-35B-A3B-v4-Standard-Mixed-Q4_K_M.gguf` + `Qwen4-35B-A3B-PLE-Q4.gguf` + `mmproj-BF16.gguf` |
| 推理引擎 | Strata terminal 0.1.78 / q4_lite engine 0.1.77，Qt-less Windows native CUDA |
| 可选引擎 | Basalt-Ada v0.10.0-ada.2（STQ 2.000bpw 8 GB 包），128K 长上下文对比配置 |
| 默认配置 | 128K 上下文、int8 KV、`--kv-resident 20480`、P-cores 专家池、DFlash2 投机解码、CPU 视觉编码器 |
| 网关 | Bifrost 2.9.1，`127.0.0.1:8080`，模型别名 `qwen4` |
| 控制台 | Poseidon Probe 1.0.0，`127.0.0.1:8790`，Tailscale Serve 暴露 |
| 实测解码 | 约 **70–113 tok/s**（短任务中位数，取决于配置和任务类型）；长上下文约 **78–96 tok/s** |
| 实测长 Prefill | Strata 约 **1,000–1,716 tok/s**（3K–116K token）；Basalt 调优 **2,610 tok/s**（128K 冷 prefill）；短提示词 TTFT 约 **0.08–0.22 s**（热请求） |

硬件原始记录见 [`configs/hardware/hardware.json`](configs/hardware/hardware.json) 和 [`docs/HARDWARE.md`](docs/HARDWARE.md)。

---

## 架构与端口

```mermaid
flowchart LR
    A["OpenBot / Pi runtime<br/>OpenAI-compatible client"] -->|"qwen4 alias"| B["Bifrost 2.9.1<br/>127.0.0.1:8080"]
    B -->|"strata-local<br/>OpenAI /v1"| C["Strata serve<br/>127.0.0.1:8081"]
    C --> D["Strata engine 0.1.77<br/>Q4K-Mixed trunk + PLE-Q4 + DFlash2"]
    C --> V["strata-vision.exe (CPU)<br/>mmproj-BF16.gguf"]
    P["Poseidon Probe 1.0.0<br/>127.0.0.1:8790"] -->|"start / stop / metrics"| C
    P -->|"health / models"| B
    T["Tailscale Serve<br/>tailnet only"] -->|"443"| B
    T -->|"8443"| P
    T -->|"8444"| C
    U["浏览器 / 手机 / 其他 tailnet 设备"] --> T
```

| 组件 | 目录 | 地址 | 说明 |
| :--- | :--- | :--- | :--- |
| Strata / Qwen4 | `<STACK_ROOT>\Qwen4` | `http://127.0.0.1:8081` | 主模型服务、Web UI、`/health`、`/metrics`、`/v1/chat/completions` |
| Bifrost | `<STACK_ROOT>\Bifrost` | `http://127.0.0.1:8080` | 本地网关；`qwen4` → `strata-local/qwen4-35b-a3b-pi-agent-v4-Standard-Q4K-Mixed` |
| Poseidon Probe | `<STACK_ROOT>\qwen4-probe` | `http://127.0.0.1:8790` | 启动/停止 Qwen4、查看状态、硬件和 Token 速率 |
| Tailscale Serve | — | `https://<TAILNET_HOST>`（443 → Bifrost）<br/>`:8443` → Probe<br/>`:8444` → Strata | 全部 tailnet-only，未使用 Funnel |

Probe 右上角“更多操作”菜单里有 **Strata** 和 **Bifrost** 入口，使用相对路径 `/go/strata`、`/go/bifrost`；探针服务端根据当前访问的 Host 自动跳转到本地端口或 Tailscale Serve 地址。

---

## 模型与文件清单

| 角色 | 路径 | 大小 | SHA-256（实测） |
| :--- | :--- | ---: | :--- |
| 主 GGUF（Q4K-Mixed） | `Qwen4/models/Qwen4-35B-A3B-v4-Standard-Mixed-Q4_K_M.gguf` | 19,562,020,064 B（18.22 GiB） | `e97d54bd1da0d1535c1e850645700a94e9617c5e87934e0ea0583a502503dbf4` |
| PLE sidecar（Q4） | `Qwen4/models/Qwen4-35B-A3B-PLE-Q4.gguf` | 11,520,226,288 B | `2d98fe1c307fa80497dfc5e10ac47afddee0154a210f420431fe51831cda2c60` |
| 视觉投影（BF16） | `Qwen4/models/mmproj-BF16.gguf` | 902,822,144 B（861 MiB） | `db3ccef727493272bd338ca87a3e186caaf5fe442118de1c561f7e07ac15a70e` |
| Strata 原生 trunk | `Qwen4/strata/trunk40.gguf` | 19,562,028,320 B | `3963b18ff369d1020b79668681290406dbaf16d991472259c17362973fa05475` |
| Strata pack | `Qwen4/strata/pack/` | 约 750 MiB | 由主 GGUF 生成的 dense.bin / tokenizer / expert 索引 |
| DFlash2 drafter | `Qwen4/strata/qwen4-dflash2.q4_0-selq4.pack` | 222,655,488 B | `5998c27230a728413d0011a3f9522ea9f856b1ccd8d7f078c4a3335b62ff008b` |
| MTP sidecar | `Qwen4/strata/mtp-rt-iq4nl/` | 约 497 MiB | 提供 `draft_vocab.bin`；`--draft-fallback none` 不加载 MTP 层 |

- 主 GGUF 与 PLE 的 SHA-256 与上游 [`SHA256SUMS-v4`](https://github.com/YanYunCY/qwen4-ultra-pi-agent/blob/main/SHA256SUMS-v4) 一致。
- 完整清单与来源见 [`configs/models/manifest.json`](configs/models/manifest.json)、[`checksums.sha256`](checksums.sha256) 和 [`docs/PROVENANCE.md`](docs/PROVENANCE.md)。
- 上游来源：主模型 [`Yanyun233/Qwen4-35B-A3B-Pi-Agent-v4-Mixed-GGUF`](https://huggingface.co/Yanyun233/Qwen4-35B-A3B-Pi-Agent-v4-Mixed-GGUF)；PLE [`strata-engine/Qwen4-35B-A3B-Strata`](https://huggingface.co/strata-engine/Qwen4-35B-A3B-Strata)；视觉投影 [`unsloth/Qwen4-35B-A3B-GGUF`](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF)（rev `85a51187...`）；DFlash2 [`RadixArk/Qwen4-35B-A3B-Dflash2`](https://huggingface.co/RadixArk/Qwen4-35B-A3B-Dflash2)。

---

## 默认运行配置（128K 日常配置）

配置文件：[`configs/strata/profile-131072-dflash2-kvres20480.json`](configs/strata/profile-131072-dflash2-kvres20480.json)

> 配置示例中的 `<STACK_ROOT>`（模型与服务根目录）、`<LOCALAPPDATA>`（当前用户应用数据目录）、`<TAILNET_HOST>`（你的 Tailscale MagicDNS 主机名）需替换为实际值。

```text
Strata engine flags（精简）:
--pack <STACK_ROOT>\Qwen4\strata\pack
--native <STACK_ROOT>\Qwen4\strata\trunk40.gguf
--ple-gguf <STACK_ROOT>\Qwen4\models\Qwen4-35B-A3B-PLE-Q4.gguf --ple-io direct
--expert-profile ...\data\qwen4_strp_ranks.bin
--expert-cache auto --expert-cache-per-layer --resident-experts
--pool-affinity p-cores
--kv int8 --kv-resident 20480 --max-context 131072
--prompt-cache 1 --prompt-cache-every 0 --conversation-cache-mib 0
--prefill auto
--vision
--mtp <STACK_ROOT>\Qwen4\strata\mtp-rt-iq4nl
--draft dflash2 --draft-model ...\qwen4-dflash2.q4_0-selq4.pack
--draft-tap block-input --draft-fallback none
--spec 6 --spec-min-p 0.5
```

### 关键调优点

| 配置 | 作用与实测表现 |
| :--- | :--- |
| `--pool-affinity p-cores` | 把 MoE 专家线程绑定到 8 个 P-core，避开 E-core 在每层同步屏障上的拖累。启动日志确认：`7 pool workers on logical processors 2,4,6,8,10,12,14, the host thread on 0`。这是上游 RTX 4060 / Intel 混合核心调优中约 2.6–2.8 倍提速的关键项。 |
| `--kv int8` | KV cache 使用 int8，降低显存占用，使 131K 上下文和专家缓存可以在 8 GB VRAM 内共存。 |
| `--kv-resident 20480 --max-context 131072` | 每个 QSA 层的 131,072 个 KV cells 中有 20,480 个常驻 VRAM，其余放 pinned RAM（引擎日志：`KV streaming: 20480 of 131072 cells per QSA layer in VRAM, the K/V in 1.29 GiB of pinned RAM`）。相比未加 `--kv-resident` 的 128K 配置（专家缓存只剩 160 slots），本配置在 128K 下可保留约 900–960 个 GPU 专家槽位。 |
| `--resident-experts --expert-cache auto --expert-cache-per-layer` | 15.1–15.2 GiB 专家固定在 page-locked RAM，GPU 专家槽位按启动时可用 VRAM 自动分配（本轮启动为 920 slots / 1.39 GiB；基准轮为 960 slots / 1.45 GiB；空闲 VRAM 更多时曾达 1000–1200 slots）。加载后日志显示 `resident RAM: ... 0 blob reads from the file`，解码阶段不重复读盘。 |
| `--prompt-cache 1 --prompt-cache-every 0 --conversation-cache-mib 0` | 只保留 1 个对话检查点，不额外分配多对话缓存，把 RAM 和 VRAM 留给专家池；重复前缀仍可命中（例如 66,498 token 的第二次请求复用 66,493 token，TTFT 约 234 ms）。 |
| `--prefill auto` | 引擎根据 8 GB 卡的可用显存自动选预填充路径；当前启动为 chunk 3072 tokens、8-slot ring、CPU share on。 |
| DFlash2 投机解码 | `--draft dflash2 --spec 6 --spec-min-p 0.5 --draft-fallback none`，日志显示窗口最高 8 tokens；真实日志中曾接受 908/1502、1174/1944、1228/1318 等草稿。DFlash2 在 8 GB 显卡上比仅 MTP 更常用，且 `--draft-fallback none` 不加载 MTP 层。 |
| 视觉输入 | `--vision` + `vision` 配置块调用 `strata-vision.exe`（CPU，`gpu:false`，`threads:12`，`max_tokens:300`）读取 `mmproj-BF16.gguf`。模型是原生多模态（`image-text-to-text`），开启后 `/health` 返回 `\"images\": true`；256×256 红圆测试图直接调用返回“红色，圆形。”，经 OpenBot 端到端返回“红色圆形。”。 |
| 思考配置 | profile 中 `thinking: \"on\"`、`reasoning_budget_tokens: 65536`、`effort: \"high\"`。Strata 启动日志显示会将 thinking 上限压到 `max_tokens` 的 49,152（65536 预算时）给最终回答留空间。 |

> 视觉编码器走 CPU 是为了不挤占 8 GB VRAM 中的专家缓存；带图请求在日志中显示 `layer-major off for this prompt: an image prompt`，并仍能保持约 1,716 tok/s 的长提示预填充（45,977 token 带图提示）。

### Profile 变体

| 文件 | 上下文 | 额外差异 | 实测/启动记录 |
| :--- | ---: | :--- | :--- |
| `profile-65536-dflash2.json` | 65,536 | 早期 64K 基准配置，无 `--kv-resident`、无 vision | 专家缓存 840 slots / 1.27 GiB；短任务解码最快（见下表） |
| `profile-131072-dflash2.json` | 131,072 | 无 `--kv-resident`、无 vision，保留 `headroom=4.5GiB` 启动方式 | 专家缓存仅 160 slots / 0.24 GiB；仅作基线存档 |
| `profile-131072-dflash2-kvres20480.json` | 131,072 | **当前日常配置**：`--kv-resident 20480` + `--vision` + 12 线程 CPU 视觉读取器 | 960–920 slots（随启动时 VRAM 浮动）；峰值 VRAM 约 7.0–7.2 GiB |

配置启动命令（Probe 的“启动 Qwen4”按钮执行同一命令；先按实际环境填写 profile 路径）：

```powershell
$py = Join-Path $env:LOCALAPPDATA 'Strata\terminal\current\python\python.exe'
$sp = Join-Path $env:LOCALAPPDATA 'Strata\terminal\current\strata.py'
$env:STRATA_ALLOWED_HOSTS = '<TAILNET_HOST>'  # 仅通过 Tailscale Serve 访问 Strata Web UI 时需要
& $py $sp serve `
  --profile '.\configs\strata\profile-131072-dflash2-kvres20480.json' `
  --host 127.0.0.1 --port 8081 --parallel 1
```

或使用仓库内脚本 [`scripts/start-strata.ps1`](scripts/start-strata.ps1)：它会读取 profile，把 `<STACK_ROOT>` 和 `<LOCALAPPDATA>` 替换为 `-StackRoot`（默认是仓库上一级目录）与当前用户目录后写入临时文件再启动。日常更推荐从 Probe 页面启动/停止，便于统一管理状态和日志。

---

## 性能数据（RTX 4060 Laptop 8 GB + 48 GB RAM, Windows 11, Strata 0.1.77）

### 短任务基准（`qwen4-bench-short.py`，各 3 次取中位数，解码 tok/s）

| 配置 | 中文对话 | 代码 | Thinking (`high`) | 并行工具调用 | 峰值 VRAM | 热 TTFT（中位） |
| :--- | ---: | ---: | ---: | ---: | ---: | :--- |
| 64K profile（840 slots） | **86.74** | **113.56** | **109.45** | **77.00** | 7,058 MiB | 0.078 / 0.078 / 0.078 / 0.156 s |
| 128K + `--kv-resident 20480`（960 slots，`128k_kvres`） | 79.18 | 102.20 | 101.21 | 69.72 | 7,176 MiB | 0.093 / 0.094 / 0.079 / 0.187 s |
| 128K + `--kv-resident 20480`（1200 slots，标注 `hdmi_off` 的轮次） | 64.24 | 71.40 | 82.59 | 56.28 | 7,066 MiB | 0.109 / 0.109 / 0.093 / 0.219 s |

- 测试提示词：1 条中文 TCP 拥塞控制解释、1 条 Python LRU cache、1 条概率题（thinking）、1 条 5 工具并行调用；`temperature=0`、`seed=31415`，流式返回。
- `128k_kvres` 与 `1200slots_hdmi_off` 两轮不是单变量对照（启动时显示/占用、槽位数和轮次不同），后者实测反而更慢；原始行保留在 [`bench/results/`](bench/results)，不做因果推断。
- 短提示 `prefill_tps`（`prompt_tokens / TTFT`）受请求固定开销影响很大，适合看 TTFT 而不是当作真实 prefill 吞吐；详见 [`docs/PERFORMANCE.md`](docs/PERFORMANCE.md)。

### 长上下文 Prefill 与解码（Strata 引擎日志，日常 128K 配置）

| 请求 | 输入 token | 读取耗时 | Prefill 速度 | 生成/解码 |
| :--- | ---: | ---: | ---: | :--- |
| 长技术文档，冷 prefill | 66,498 | 41,172 ms | **1,615.1 tok/s** | 51 tok，47.2 tok/s |
| 同一 66K 前缀第二次请求 | 66,493 复用 + 5 新读 | 234 ms | 前缀命中 | 64 tok，54.9 tok/s |
| 超长文档 | 116,124 | 72,979 ms | **1,591.2 tok/s** | 41 tok，44.6 tok/s |
| 带图提示 | 45,977 | 26,788 ms | **1,716.3 tok/s** | 307 tok，96.1 tok/s |
| 日常问答 | 5,381 | 3,594 ms | 1,497.2 tok/s | 1,444 tok，85.3 tok/s |
| 短中长提示 | 3,420 | 2,148 ms | 1,592.3 tok/s | 421 tok，82.3 tok/s |
| 中等提示 | 6,168 | 4,110 ms | 1,500.6 tok/s | 451 tok，78.1 tok/s |

- 长上下文 prefill 整体约 **1,000–1,716 tok/s**；解码在长思考/长输出会话中约 **76–120 tok/s**（取决于内容和草稿接受率）。
- 原始速度基准 JSON/JSONL 在 [`bench/results/`](bench/results)；完整表、方法和缓存行为见 [`docs/PERFORMANCE.md`](docs/PERFORMANCE.md)。

### Basalt 128K 调优对比（`Qwen4-35B-A3B-STQ-2.000bpw-6GB-8GB`）

| 配置（128K 上下文） | 中文 / 代码 / 思考 / 并行工具（tok/s） | 128K 预填充（tok/s） | 128K TTFT | 128K 解码（tok/s） |
| :--- | ---: | ---: | ---: | ---: |
| Strata 原配置 | **86.3 / 114.0 / 111.2 / 74.5** | 1,590 | 80.5 s | **51.7** |
| Basalt 无 `--kv-resident` | 74.9 / 63.3 / 87.7 / 58.6 | 2,229 | 57.4 s | 42.9 |
| **Basalt `--kv-resident 20480` + `--kv nvfp4`** | 76.3 / 64.5 / 89.3 / 61.7 | **2,610** | **49.1 s** | 43.3 |
| Basalt `--kv-resident 32768` + `--kv nvfp4` | 74.5 / 62.7 / 86.5 / 60.1 | 2,566 | 49.9 s | 43.8 |
| Basalt `--kv-resident 20480` + `--kv int8` | 76.7 / 64.7 / 83.5 / 59.6 | 2,494 | 51.3 s | 42.5 |

短任务为 2–3 次中位数；128K 测试使用 128,041 token 提示词。上表为 `--vram-reserve-mib 700` 的对比。当前推荐追加 `--vram-reserve-mib 500`：3,453 专家槽，短任务中位 **94.5 / 70.9 / 104.1 / 62.2 tok/s**，长文档 130,005 token 预填充 **2,672 tok/s**、TTFT **48.7 s**；日常短任务仍以 Strata 更快。32K 调优过程、完整数据和启动命令见 [`docs/PERFORMANCE.md`](docs/PERFORMANCE.md) 第 6 节，原始结果见 [`bench/results/summary_basalt_tuning.json`](bench/results/summary_basalt_tuning.json)。

---

## Bifrost 网关

- 版本：Bifrost `2.9.1`，监听 `127.0.0.1:8080`，应用数据目录 `<STACK_ROOT>\Bifrost`。
- Provider `strata-local` → `http://127.0.0.1:8081`，`allow_private_network=true`，请求超时 900 秒，仅允许 chat completion / streaming。
- 路由规则 `qwen4-short-alias`：`model == 'qwen4'` → `strata-local/qwen4-35b-a3b-pi-agent-v4-Standard-Q4K-Mixed`。
- 健康检查：`GET /health` 返回 `{"status":"ok",...}`；模型目录只列出 1 个本地目标。
- 示例配置：[`configs/bifrost/config.example.json`](configs/bifrost/config.example.json)。请在 Bifrost 管理界面创建虚拟 API Key，并填入 Probe 的 `.env.local` 的 `BIFROST_API_KEY`。

详细说明：[`docs/BIFROST.md`](docs/BIFROST.md)。

---

## Poseidon Probe 控制台

- 版本：`poseidon-probe 1.0.0`（React 19 + Vite 8 + Express 5 + Tailwind v4 + Liquid Glass UI），源码目录 `<STACK_ROOT>\qwen4-probe`。
- 访问：本地 `http://127.0.0.1:8790`；Tailscale `https://<TAILNET_HOST>:8443`。
- 功能：显示 Qwen4/Strata 状态、Bifrost/Tailscale/Poseidon API 链路、GPU/VRAM/RAM/CPU、Token 速率与历史曲线；一键启动/停止 Qwen4（停止前确认）；右上角菜单可切换 Graphite/Mist 背景、自动刷新、打开 Strata/Bifrost 页面、查看诊断信息和退出登录。
- 安全：只监听 `127.0.0.1`；Tailscale Serve 仅 tailnet；登录密码以 scrypt 哈希保存，HMAC-SHA256 签名会话 Cookie，CSRF 校验和登录限速；只接受配置过的 Host/Origin，带 CSP/HSTS 等响应头。
- 自启动：Windows 计划任务 `Qwen4Probe` 在用户登录时运行 `scripts\run-probe-hidden.vbs`（只启动 Probe，不自动启动 Qwen4）。
- 配置示例：[`configs/probe/.env.example`](configs/probe/.env.example)。本地 `.env.local` 中的密码哈希、session secret、API Key 不入库。
- Tailscale Serve 配置由 `scripts/expose-tailscale.ps1` 应用（443 既有 Bifrost 映射保持不变，8443 → 8790，8444 → 8081）。

详细说明：[`docs/PROBE.md`](docs/PROBE.md)。

---

## 目录结构

```text
qwen4-35b-a3b-local-stack/
├─ README.md                         本文件
├─ checksums.sha256                  模型文件 SHA-256
├─ .gitignore                        忽略密钥、模型、日志、运行时
├─ configs/
│  ├─ hardware/hardware.json         CPU / RAM / GPU / 存储 / Tailscale 记录
│  ├─ models/manifest.json           模型文件清单、大小、来源、哈希
│  ├─ strata/                        Strata profile（64K / 128K / 128K+kvres+vision）
│  ├─ bifrost/config.example.json    Bifrost 配置示例
│  └─ probe/.env.example             Probe 环境配置示例
├─ docs/
│  ├─ HARDWARE.md                    硬件与内存预算
│  ├─ STRATA.md                      Strata / Qwen4 调优与启动说明
│  ├─ BIFROST.md                     网关配置与运行方式
│  ├─ PROBE.md                       控制台架构、安全、Tailscale 与菜单
│  ├─ PERFORMANCE.md                 跑分方法、完整表格、长上下文数据
│  └─ PROVENANCE.md                  来源与校验和
├─ bench/
│  ├─ qwen4-bench-short.py           短任务速度基准脚本
│  ├─ qwen4-longtest.py             长文本测试脚本
│  ├─ qwen4-longtest-128k.py        128K 长文本测试脚本
│  └─ results/                       实测 summary / jsonl 原始数据
└─ scripts/
   ├─ start-strata.ps1               独立启动 Strata（日常推荐用 Probe 启动）
   └─ expose-tailscale.ps1           应用 Tailscale Serve 映射（8443 + 8444）
```

---

## 仓库说明

- **不包含**：模型权重（主 GGUF/PLE/mmproj/trunk/pack/MTP/DFlash2）、Bifrost 虚拟 Key 与管理员凭据、Probe 的 `.env.local`、密码哈希、`PROBE_SESSION_SECRET`、日志数据库 `logs.db`/`config.db`、Probe 的 `.probe-runtime/` 和 `shots/`。
- **许可证**：模型、LoRA、Strata、Bifrost、Liquid Glass UI、Paper Shaders 各自遵循其上游许可证；本仓库主要是配置和记录，尚未额外声明开源许可证，公开推送前请自行选择并补充 `LICENSE`。

---

## 参考与致谢

- 上游模型与量化：`Yanyun233/Qwen4-35B-A3B-Pi-Agent-v4-Mixed-GGUF`、`strata-engine/Qwen4-35B-A3B-Strata`、`unsloth/Qwen4-35B-A3B-GGUF`、`RadixArk/Qwen4-35B-A3B-Dflash2`
- 参考仓库与 Windows/RTX 4060 调优：`YanYunCY/qwen4-ultra-pi-agent`（`docs/WINDOWS.md`、`scripts/start-qwen4-strata-windows.ps1`）
- 推理引擎：[`Niko1221/Strata`](https://github.com/Niko1221/Strata)（terminal 0.1.78 / engine 0.1.77）
- 网关：Bifrost 2.9.1（`@maximhq/bifrost`）
- 控制台：Liquid Glass UI by `bilalgursen`（MIT）、Paper Shaders `0.0.84`（Apache-2.0）、Phosphor Icons、Inter / Newsreader 字体（自托管）
