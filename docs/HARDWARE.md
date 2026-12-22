# 硬件与内存预算（实测记录）

采集日期：2026-12-20，来源：Windows CIM、`nvidia-smi`、Strata `/metrics` 与引擎日志。结构化版本见 [`../configs/hardware/hardware.json`](../configs/hardware/hardware.json)。

> 本文件记录性能相关的硬件规格与内存预算。

## 1. 整机

| 项目 | 值 |
| :--- | :--- |
| 类型 | Windows 11 笔记本 |
| 系统 | Windows 11 专业版，版本 10.0.26100，x64 |
| 对外访问 | Tailscale Serve 仅向自己的 tailnet 发布（Bifrost 443、Probe 8443、Strata 8444），未使用 Funnel |

## 2. CPU

| 项目 | 值 |
| :--- | :--- |
| 型号 | Intel Core i7-14650HX |
| 核心 / 线程 | 16 物理核 / 24 逻辑线程 |
| 大小核 | 8 P-core（16 线程）+ 8 E-core |
| 标称基础频率 | 2.2 GHz（CIM `MaxClockSpeed=2200`） |
| Strata 使用方式 | `--pool-affinity p-cores`：7 个专家 pool worker 绑在逻辑处理器 2,4,6,8,10,12,14（每个物理 P-core 一个），host 线程在 0 并参与排空；日志确认 `hybrid CPU detected (8 P-cores / 16 threads, 8 E-cores), pool workers: 7` |

> 上游 RTX 4060 调优指南的核心发现同样适用于这台机器：默认混合调度会让 E-core 拖慢每层 MoE 屏障，锁定 P-cores 是解码从 20–30 tok/s 提升到 60–110 tok/s 的关键。

## 3. 内存

| 项目 | 值 |
| :--- | :--- |
| 营销容量 | 48 GB |
| 实际可见 | 51,229,024,256 B ≈ 47.71 GiB |
| 配置 | 2 × 24 GiB（25,769,803,776 B），双通道 |
| 频率 | 5600 MT/s（Speed 与 ConfiguredClockSpeed 均为 5600） |

### Strata 内存占用（日常 128K + kvres 配置，最近一次启动日志）

| 用途 | 大小 / 行为 |
| :--- | :--- |
| 固定专家（pinned RAM） | `15.21 GiB page-locked cache complement`；`resident RAM mode: 15.21 GiB of experts in RAM (page-locked), 920 in the GPU cache`（基准轮曾为 15.14 GiB / 960 slots） |
| KV 常驻部分 | `kv-resident 20480`：每 QSA 层 131,072 cells 中 20,480 个在 VRAM，其余在 `1.29 GiB` pinned RAM |
| 内存保护 | 引擎启动：`memory guard: limit 47.7 GiB ... available 26.9 GiB, floor 2560 MiB` |
| 实际系统占用（跑 45,977 token 带图请求时采样） | 已用约 39.35 GB / 51.23 GB（`/metrics` 采样：`memUsed=39,349,010,432 B`，GPU 利用率 79%，温度 60 °C，功耗 59.3 W / 120 W） |
| 结论 | 48 GB 内存足以同时容纳 15.1–15.2 GiB pinned experts、1.29 GiB KV、Windows/OpenBot/Bifrost/Probe；剩余 RAM 仍能作为 page cache 和桌面应用空间。 |

> 上游文档的 32 GB 机器需要 `STRATA_RESIDENT_HEADROOM_GIB=4.5~5.5` 来躲避 Windows pinned-memory 上限；此环境为 48 GB，当前 profile 没有设置该变量，而是通过 `--kv-resident 20480`、`--conversation-cache-mib 0`、`--prompt-cache 1` 和自动专家缓存来控制占用。

## 4. GPU

| 项目 | 值 |
| :--- | :--- |
| 独显 | NVIDIA GeForce RTX 4060 Laptop GPU |
| 显存 | 8,188 MiB（8 GB GDDR6） |
| Compute capability | 8.9（Ada Lovelace） |
| 驱动 | 621.47（Windows 驱动号 32.0.16.2147，CUDA 13.5） |
| 频率上限（nvidia-smi） | SM 3105 MHz，显存 8001 MHz |
| 功耗上限（probe 采样） | 120 W |
| 核显 | Intel UHD Graphics，驱动 32.0.101.6790 |

### 显存分配与实测

- 加载完成时引擎日志：`1014 MiB of VRAM free with everything loaded`（当前带 vision 的启动）；基准轮峰值为 `7,176 MiB`，64K 轮为 `7,058 MiB`。
- 模型/缓存/草稿头占用大头，桌面显示、浏览器和远程桌面软件也会占一些 VRAM；因此每次启动的自动专家缓存可能在 920–1200 slots 之间浮动（本轮为 920 slots / 1.39 GiB；基准轮为 960 slots / 1.45 GiB）。
- 启动日志会提示：VRAM 低于 1024 MiB 时 Windows 可能把显存换到系统内存并导致解码骤降；如果观察到速度异常，可加 `--vram-reserve-mib 1024` 或降低 `--max-context`。当前配置启动后约剩 1.0 GiB，实测速度正常。
- DFlash2 在窗口最高 8 token 时仍能保持约 1.0 GiB 空闲显存（`draft head 220.6 MiB + drafter 449 MiB`）。

## 5. 存储

| 类型 | 总线 / 容量 | 标称 TBW | 在本栈中的用途 |
| :--- | :--- | ---: | :--- |
| 系统 NVMe SSD | NVMe 512 GB | 300 TB | 系统、应用与运行环境 |
| 模型 NVMe SSD | NVMe 2048 GB | 900 TB | 模型权重、Strata pack、Bifrost 与 Probe |
| 外置 SSD | USB 4096 GB | — | 外部存储 |

- 模型权重总计约 31 GB（主 GGUF 18.22 GiB + PLE 10.73 GiB + mmproj 0.84 GiB）；加上 trunk/pack/MTP/DFlash2 约 51 GB 级。
- 加载完成后解码阶段日志为 `0 blob reads from the file`（专家来自 pinned RAM + GPU cache；GGUF 启动时读取约 1.56 GB）。
- 实际 SMART TBW 因权限限制尚未读取；表中的 TBW 为同规格官方标称值。
