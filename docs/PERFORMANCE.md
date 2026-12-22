# 性能实测与统计方法

环境：Windows 11 笔记本（i7-14650HX，48 GB DDR5-5600，RTX 4060 Laptop 8 GB）、Strata terminal 0.1.78 / engine 0.1.77、模型 `Qwen4-35B-A3B-v4-Standard-Mixed-Q4K-Mixed` + PLE-Q4、DFlash2。数据来自 2026-12-17 至 2026-12-20 实测。

## 1. 基准脚本与口径

脚本：[`../bench/qwen4-bench-short.py`](../bench/qwen4-bench-short.py)

- 通过 `http://127.0.0.1:8081/v1/chat/completions` 流式调用，`temperature=0`、`seed=31415`，每个任务 3 次；先发一条 warm-up 请求并丢弃。
- 四个任务：
  1. `zh_chat`：用中文解释 TCP 拥塞控制（慢启动/拥塞避免/快重传/快恢复、Reno vs CUBIC），`max_completion_tokens=512`，`reasoning_effort=none`。
  2. `code`：Python LRU cache（O(1) get/put、TTL、线程安全、10 个 unittest），`max_completion_tokens=512`，`reasoning_effort=none`。
  3. `thinking`：概率题（4 红 5 蓝 6 绿，取 3 个且至少 1 红，求三色都出现），`reasoning_effort=high`，上限 512。
  4. `tool_parallel`：并行调用 5 个工具（Tokyo/Paris/New York 天气、NVDA/AAPL 股价、USD→EUR 250），提供 3 个函数定义，`reasoning_effort=none`。
- **`tok_s`（解码速度）**：`(completion_tokens - 1) / (最后有效 delta 时间 - 首个有效 delta 时间)`；取 3 次中位数。
- **`ttft`**：从请求开始到第一个非空 content / reasoning_content / tool_call delta；取 3 次中位数。
- **`prefill_tps`（短提示表观值）**：`prompt_tokens / ttft`。由于短提示的 `ttft` 包含 HTTP 建连/调度/首 token 固定开销（且部分首轮为冷启动，TTFT 0.5–0.7 s），该数值只适合横向参考，**不等于**真实长上下文 prefill 吞吐；long-context 实测见第 4 节。
- **峰值显存**：benchmark 采样线程每 0.5 秒调用 `nvidia-smi --query-gpu=memory.used` 记录最大值（MiB）。
- 原始数据（每个请求一行 JSON）完整保存在 [`../bench/results/`](../bench/results)：
  - `speed_v4_std_q4k_64k.jsonl` / `summary_v4_std_q4k_64k.json`
  - `speed_v4_std_q4k_128k_kvres.jsonl` / `summary_v4_std_q4k_128k_kvres.json`
  - `speed_v4_std_q4k_128k_1200slots_hdmi_off.jsonl` / `summary_v4_std_q4k_128k_1200slots_hdmi_off.json`

## 2. 短任务结果（中位数）

### 2.1 解码速度（tok/s）

| 配置 | zh_chat | code | thinking (`high`) | tool_parallel | 峰值 VRAM |
| :--- | ---: | ---: | ---: | ---: | ---: |
| 64K profile（`v4_std_q4k_64k`，840 slots） | **86.74** | **113.56** | **109.45** | **77.00** | 7,058 MiB |
| 128K + `--kv-resident 20480`（`v4_std_q4k_128k_kvres`，960 slots） | 79.18 | 102.20 | 101.21 | 69.72 | 7,176 MiB |
| 128K + `--kv-resident 20480`（`v4_std_q4k_128k_1200slots_hdmi_off`，1200 slots） | 64.24 | 71.40 | 82.59 | 56.28 | 7,066 MiB |

### 2.2 TTFT（秒，中位数）与短提示表观 prefill（tok/s）

| 配置 | 指标 | zh_chat | code | thinking | tool_parallel |
| :--- | :--- | ---: | ---: | ---: | ---: |
| 64K（840 slots） | TTFT | 0.078 | 0.078 | 0.078 | 0.156 |
| 64K（840 slots） | 表观 prefill | 756.4 | 782.1 | 897.4 | 2,339.7 |
| 128K kvres（960 slots） | TTFT | 0.093 | 0.094 | 0.079 | 0.187 |
| 128K kvres（960 slots） | 表观 prefill | 634.4 | 648.9 | 886.1 | 1,951.9 |
| 128K kvres / 1200slots 轮次 | TTFT | 0.109 | 0.109 | 0.093 | 0.219 |
| 128K kvres / 1200slots 轮次 | 表观 prefill | 541.3 | 559.6 | 752.7 | 1,666.7 |

> 短提示 `prompt_tokens` 约 59–70（工具调用 365），`prefill_tps` 对固定开销极敏感，因此同一配置的原始行中会出现 541/756/897/2,340 tok/s 的差异；不要把它当作引擎稳态吞吐。长提示实测见下一节。

### 2.3 结果解读与注意事项

- **64K 最快**：上下文上限降低后，引擎给 GPU 专家缓存分配更多槽位（840 vs 920–960）并减少 KV 相关压力，短任务解码高约 8–13%。
- **128K 日常配置**（960 slots 轮次）在 128K 上下文下仍保持约 70–102 tok/s 的短任务解码，是当前日常 profile 的依据。
- **1200slots / hdmi_off 轮次反而更慢**（64–83 tok/s）：该轮与 kvres 轮不是单变量对照（不同启动槽位数、显示/占用状态、运行次序），原因未单独确认。原始数据原样保留，当前默认 profile 不依赖“槽位更多=更快”的假设。
- 本次抽库时的一次实时带图请求（45,977 token 提示）由 Strata 引擎日志记录为 **1,716.3 tok/s prefill、96.1 tok/s 解码**；该请求同时显示 `layer-major off for this prompt: an image prompt`，说明带图 prefill 走另一条路径但仍保持速度。

## 3. 冷/热请求与草稿接受

短任务原始 JSONL 中每个任务的第一条常为冷请求（例如 64K zh_chat 首条 TTFT 0.500 s、tok/s 86.74 是三条中位数，而首条 tok_s 与后两条接近；TTFT 中位数取 0.078 s 是因为后两条热请求）。从引擎日志可观察 DFlash2 草稿接受情况：

| 会话/请求 | 接受草稿 / 检查草稿 | 备注 |
| :--- | ---: | :--- |
| `prompt 5,381 tokens`（生成 1,444 tokens） | 908 / 1,502 | 85.3 tok/s |
| `prompt 44563 tokens`（生成 862 tokens） | 495 / 933 | 76.7 tok/s |
| `prompt 67582 tokens`（生成 1,895 tokens） | 1,174 / 1,944 | 82.5 tok/s |
| `prompt 69199 tokens`（生成 1,469 tokens） | 1,228 / 1,318 | 120.5 tok/s（高接受率样本） |

草稿接受率随文本类型波动，因此长会话解码速度会在约 44–120 tok/s 间变化；上表短任务 3 次重复的中位数更稳定，适合作为配置间对比。

## 4. 长上下文 Prefill 与解码（引擎日志原始条目）

来源：模型根目录下 `Qwen4\strata\strata-131072-kvres20480.engine.log` 的 `strata serve: prompt ...` 行。该行由引擎在请求结束时写入，包含 prompt 读取耗时、真实 prefill 吞吐和生成速度。

| 场景 | Prompt tokens | 读取/复用 | Prefill | 生成 tokens | 解码 |
| :--- | ---: | :--- | ---: | ---: | ---: |
| 长文档冷 prefill | 66,498 | 0 reused + 66,498 read in 41,172 ms | **1,615.1 tok/s** | 51 | 47.2 tok/s (1,081 ms) |
| 同一 66K 前缀二次请求 | 66,498 | 66,493 reused + 5 read in 234 ms | 前缀缓存命中 | 64 | 54.9 tok/s |
| 超长文档 | 116,124 | 0 reused + 116,124 read in 72,979 ms | **1,591.2 tok/s** | 41 | 44.6 tok/s |
| 带图长提示 | 45,977 | 0 reused + 45,977 read in 26,788 ms | **1,716.3 tok/s** | 307 | 96.1 tok/s |
| 日常对话 | 5,381 | 0 reused + 5,381 read in 3,594 ms | 1,497.2 tok/s | 1,444 | 85.3 tok/s |
| 短中长提示 | 3,420 | 0 reused + 3,420 read in 2,148 ms | 1,592.3 tok/s | 421 | 82.3 tok/s |
| 中等提示 | 6,168 | 0 reused + 6,168 read in 4,110 ms | 1,500.6 tok/s | 451 | 78.1 tok/s |
| 缓存命中示例 | 53,173 | 44,559 reused + 8,614 read in 18,472 ms | 466.3 tok/s（混合读取） | 618 | 71.6 tok/s |
| 其他长请求 | 59,997 | 53,169 reused + 6,828 read in 4,821 ms | 1,416.3 tok/s（新读部分） | 135 | 74.2 tok/s |
| 其他长请求 | 67,582 | 60,131 reused + 7,451 read in 4,982 ms | 1,495.7 tok/s | 1,895 | 82.5 tok/s |
| 其他长请求 | 69,199 | 67,578 reused + 1,621 read in 1,556 ms | 1,041.6 tok/s | 1,469 | 120.5 tok/s |
| 其他长请求 | 70,809 | 69,195 reused + 1,614 read in 1,614 ms | 1,000.2 tok/s | 368 | 91.9 tok/s |
| 工具/多轮混合会话 | 44,563 | 0 reused + 44,563 read in 51,599 ms | 863.6 tok/s（该轮较慢） | 862 | 76.7 tok/s |

**结论**：

- 真实长上下文 prefill 大多在 **1,000–1,716 tok/s**，冷启动读完整 66K/116K 文档时分别约 1,615 / 1,591 tok/s；单轮极低值出现在 44,563 token 的混合会话（864 tok/s，可能受当时后台任务/显存/CPU 争用影响）。
- 前缀缓存（`--prompt-cache 1`）有效：66,498 token 再次请求只读 5 个新 token，TTFT 234 ms；53K 请求复用 44,559 token 后读 8,614 token 用 18.5 s。
- 解码速度与文本类型和草稿接受率强相关：短任务基准 70–113 tok/s，长思考/工具调用中常见 76–96 tok/s，高接受率时可到 120 tok/s。
- 错误/注意：以上数字均来自实际运行日志；不同轮次的实验条件并不完全一致（尤其是 `hdmi_off` 轮），比较时请引用配置名并参考原始 JSONL。

## 5. 复现命令

先确保 Qwen4 在 8081 运行（Probe 启动，或 `scripts\start-strata.ps1`）：

```powershell
cd bench
python qwen4-bench-short.py my_label
# 输出：bench/results/speed_my_label.jsonl + bench/results/summary_my_label.json
```

> 仓库中的 `qwen4-bench-short.py` 已将 `OUT_DIR` 改为脚本旁的 `results` 目录，便于直接复现；用 `QWEN4_BASE_URL` 可切换端点（默认 `http://127.0.0.1:8081`，Basalt 示例为 `http://127.0.0.1:8090`）。长文本脚本 `qwen4-longtest-128k.py` 支持 `QWEN4_LONGTEST_DOC`（默认本仓库 `README.md`）、`QWEN4_LONGTEST_CHARS`（默认 255000）和 `QWEN4_BASE_URL`。

## 6. Basalt 调优对比（128K）

Basalt-Ada v0.10.0-ada.2，包 `Qwen4-35B-A3B-STQ-2.000bpw-6GB-8GB.basalt`，环境为驱动 621.47 / CUDA 13.5。除注明外共用 `--mmap-experts --ple-io direct --vision dynamic --ram-reserve-mib 2048 --vram-reserve-mib 700`；短任务口径同第 1 节，原始数据见 [`../bench/results/summary_basalt_tuning.json`](../bench/results/summary_basalt_tuning.json)、[`speed_basalt32_tuning.jsonl`](../bench/results/speed_basalt32_tuning.jsonl) 和 [`speed_basalt128_tuning.jsonl`](../bench/results/speed_basalt128_tuning.jsonl)。

### 6.1 32K 上下文调优（解码 tok/s，中位数）

| 配置 | `zh_chat` | `code` | `thinking` | `tool_parallel` |
| :--- | ---: | ---: | ---: | ---: |
| Strata 原配置（A/B 轮） | 82.18 | **112.38** | **110.45** | 66.10 |
| Basalt 原配置（RTX40，resident，int8，MTP spec8） | 51.18 | 46.72 | 60.96 | 62.90 |
| Basalt-RTX40 + mmap/nvfp4，MTP spec4 | 64.98 | 50.81 | 65.02 | 60.77 |
| Basalt-Ada + mmap/nvfp4，MTP spec4 | 67.35 | 52.45 | 70.11 | **69.56** |
| Basalt-Ada + mmap/nvfp4，DFlash2 spec4 | **90.84** | 67.16 | 100.29 | 61.57 |

- `--mmap-experts` 在本机比 `--resident-experts` 明显更快，且避免专家因页文件偏小而溢到 SSD；`--ple-io direct` 保留。
- Basalt-Ada 在同参数下优于 Basalt-RTX40；DFlash2 `spec 4` 适合对话/代码/思考，MTP `spec 4` 适合并行工具调用。
- 短任务仍以 Strata 原配置更快；Basalt 的优势在长上下文预填充与 TTFT。

### 6.2 128K 上下文候选（短任务为 2–3 次中位数；长文档 128,041 token）

| 配置 | 中文 / 代码 / 思考 / 工具（tok/s） | 预填充（tok/s） | TTFT | 解码（tok/s） | 总耗时 |
| :--- | ---: | ---: | ---: | ---: | ---: |
| Strata 原配置（int8 KV，kvres 20480，DFlash2 spec6） | **86.29 / 113.96 / 111.19 / 74.54** | 1,590.3 | 80.52 s | **51.72** | 81.75 s |
| Basalt 无 `--kv-resident` | 74.90 / 63.25 / 87.69 / 58.60 | 2,229.2 | 57.44 s | 42.89 | 58.91 s |
| **Basalt + nvfp4 KV + `--kv-resident 20480`** | 76.26 / 64.45 / 89.28 / 61.66 | **2,609.8** | **49.06 s** | 43.33 | **50.52 s** |
| Basalt + nvfp4 KV + `--kv-resident 32768` | 74.53 / 62.65 / 86.47 / 60.08 | 2,566.4 | 49.89 s | 43.84 | 51.33 s |
| Basalt + int8 KV + `--kv-resident 20480` | 76.67 / 64.73 / 83.48 / 59.64 | 2,493.8 | 51.34 s | 42.45 | 52.83 s |

- 128K 场景最优为 `--kv nvfp4 --kv-resident 20480`：预填充比 Strata 快约 64%，TTFT 少 31.4 s，64 token 总耗时少 38%；短任务及 128K 解码仍以 Strata 更快。
- 同脚本 28K 文档（27,954 token）：Strata 1,636.8 tok/s / TTFT 17.08 s / 解码 50.4；Basalt 原配置 2,189.7 / 12.77 s / 41.6；调优配置 2,484.8 / 11.25 s / 49.2。

### 6.3 显存保留与专家槽位（128K）

`--expert-cache auto` 的专家槽位随启动时可用 VRAM 变化；降低 `--vram-reserve-mib` 可把更多显存留给专家缓存。短任务为 2–3 次中位数。

| `--vram-reserve-mib` | 启动专家槽位 | 中文 / 代码 / 思考 / 工具（tok/s） | 峰值 VRAM |
| ---: | ---: | ---: | ---: |
| 700（默认） | 2,919 | 72.8 / 60.9 / 81.8 / 55.6（2 次） | 7,208 MiB |
| 600 | 3,327 | 80.9 / 68.5 / 87.7 / 62.7（2 次） | 7,306 MiB |
| **500（推荐）** | **3,453** | **94.5 / 70.9 / 104.1 / 62.2（3 次）** | 7,404 MiB |

- 500 MiB 下 130,005 token 长文档实测预填充 **2,671.9 tok/s**、TTFT **48.66 s**、解码 **47.4 tok/s**；继续下调会压缩 Windows 显存余量，未采用。
- 原始数据见 [`speed_basalt128_reserve_tuning.jsonl`](../bench/results/speed_basalt128_reserve_tuning.jsonl) 与 [`summary_basalt_tuning.json`](../bench/results/summary_basalt_tuning.json)。

### 6.4 128K 推荐启动配置

```powershell
cd <STACK_ROOT>\basalt-ada\basalt-v0.10.0-ada.2-windows-x64
.\bin\basalt.exe serve <STACK_ROOT>\basalt-rtx40\models\Qwen4-35B-A3B-STQ-2.000bpw-6GB-8GB.basalt `
  --alias qwen4-35b-a3b-pi-agent-v4-Standard-Q4K-Mixed `
  --mmap-experts --ple-io direct --kv nvfp4 --kv-resident 20480 `
  --max-context 131072 --drafter dflash2 --spec 4 --vision dynamic `
  --ram-reserve-mib 2048 --vram-reserve-mib 500 --host 127.0.0.1 --port 8081
```

> `--alias` 用于让 Bifrost 的 `qwen4` 路由直接复用该服务；直连 `/v1` 时可省略。
