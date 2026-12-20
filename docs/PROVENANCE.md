# 来源与校验和

整理日期：2026-12-20

## 1. 组件来源

| 组件 | 版本 / 来源 | 备注 |
| :--- | :--- | :--- |
| Base model | [`Qwen/Qwen4-35B-A3B`](https://huggingface.co/Qwen/Qwen4-35B-A3B) | Apache-2.0；40 层混合 GDN/全注意力 MoE，原生支持图像输入 |
| Pi-Agent LoRA | `jamesarslan/Qwen4-35B-A3B-Pi-Agent-LoRA` v3.0（rev `08c9142`） | 由量化仓库在 BF16 合并后量化 |
| 主 GGUF | [`Yanyun233/Qwen4-35B-A3B-Pi-Agent-v4-Mixed-GGUF`](https://huggingface.co/Yanyun233/Qwen4-35B-A3B-Pi-Agent-v4-Mixed-GGUF) `Qwen4-35B-A3B-v4-Standard-Mixed-Q4_K_M.gguf` | SHA-256 与上游 `SHA256SUMS-v4` 一致 |
| PLE sidecar | [`strata-engine/Qwen4-35B-A3B-Strata`](https://huggingface.co/strata-engine/Qwen4-35B-A3B-Strata) rev `be0314cb8e869650794a139c336a62af475ec561`，`Qwen4-35B-A3B-PLE-Q4.gguf` | SHA-256 与上游清单一致 |
| Vision projector | [`unsloth/Qwen4-35B-A3B-GGUF`](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF) rev `85a51187d937d87d799be9a10fa30732ee31432c`，`mmproj-BF16.gguf` | 下载后校验 SHA-256 与官方一致 |
| DFlash2 drafter | [`RadixArk/Qwen4-35B-A3B-Dflash2`](https://huggingface.co/RadixArk/Qwen4-35B-A3B-Dflash2) | 打包为 `qwen4-dflash2.q4_0-selq4.pack` |
| MTP sidecar | `unsloth/Qwen4-35B-A3B-GGUF` 的 `MTP/mtp-Qwen4-35B-A3B-Q8_0.gguf` | 用 Strata `qwen4_mtp_rt.py --experts iq4_nl` 打包到 `mtp-rt-iq4nl/` |
| Strata | `Niko1221/Strata`（Web UI 品牌链接 `https://github.com/Niko1221/Strata`）；terminal 0.1.78 / q4_lite engine 0.1.77 | 官方下载包 `strata-q4-lite-0.1.77-cuda12.tar.gz` |
| 参考仓库 | [`YanYunCY/qwen4-ultra-pi-agent`](https://github.com/YanYunCY/qwen4-ultra-pi-agent) | 本仓库采用其 README + docs + configs + eval 的组织方式；Windows/RTX 4060 调优思路见其 `docs/WINDOWS.md` |
| Bifrost | `@maximhq/bifrost` v2.9.1 | 配置示例按 Bifrost 2.9.1 的 `providers` / `routing_rules` 结构整理 |
| Poseidon Probe | `poseidon-probe@1.0.0` | 配套控制台为独立的 `qwen4-probe` 项目 |
| 第三方 UI 组件 | Liquid Glass UI by `bilalgursen`（MIT）；Paper Shaders `0.0.84`（Apache-2.0）；Phosphor Icons；Inter / Newsreader 字体 | 用于 Probe 控制台界面 |

## 2. 模型文件 SHA-256（2026-12-20 计算）

```text
e97d54bd1da0d1535c1e850645700a94e9617c5e87934e0ea0583a502503dbf4  Qwen4/models/Qwen4-35B-A3B-v4-Standard-Mixed-Q4_K_M.gguf
2d98fe1c307fa80497dfc5e10ac47afddee0154a210f420431fe51831cda2c60  Qwen4/models/Qwen4-35B-A3B-PLE-Q4.gguf
db3ccef727493272bd338ca87a3e186caaf5fe442118de1c561f7e07ac15a70e  Qwen4/models/mmproj-BF16.gguf
3963b18ff369d1020b79668681290406dbaf16d991472259c17362973fa05475  Qwen4/strata/trunk40.gguf
5998c27230a728413d0011a3f9522ea9f856b1ccd8d7f078c4a3335b62ff008b  Qwen4/strata/qwen4-dflash2.q4_0-selq4.pack
```

- 同样的内容保存在 [`../checksums.sha256`](../checksums.sha256)（路径相对于模型与服务根目录）。
- 主 GGUF 与 PLE 的哈希和上游发布清单一致；`trunk40.gguf` 是由主 GGUF 原位拆分生成的 Strata 原生 trunk，因此哈希不同是预期的。
- `pack/`、`mtp-rt-iq4nl/` 为多文件目录，哈希未逐文件列出；其生成方式见上表和 `configs/models/manifest.json`（列出 MTP 文件大小）。

## 3. 仓库内容

- `configs/strata/`：64K、128K 与 128K + `--kv-resident 20480` + vision 三套 Strata profile。
- `configs/bifrost/`、`configs/probe/`：Bifrost 与 Poseidon Probe 的配置示例。
- `configs/hardware/`、`configs/models/`：硬件规格记录与模型文件清单（大小、来源、SHA-256）。
- `bench/`：短任务与长文本基准脚本，以及原始 `summary_*.json` / `speed_*.jsonl`。
- `scripts/`：启动 Strata 与配置 Tailscale Serve 的 PowerShell 脚本。
- `docs/`：硬件、Strata、Bifrost、Probe、性能与来源说明。

## 4. 版本库外文件

- 模型权重与生成文件：`Qwen4/models/*.gguf`、`Qwen4/strata/trunk40.gguf`、`pack/`、`mtp-rt-iq4nl/`、`*.pack`、`*.safetensors`、`*.f32`。
- 密钥与凭据：Bifrost 虚拟 Key 与管理员凭据、Probe 的 `.env.local`（`PROBE_PASSWORD_HASH`、`PROBE_SESSION_SECRET`、`BIFROST_API_KEY`、`POSEIDON_API_KEY`）。
- 运行数据：`config.db*`、`logs.db*`、`.probe-runtime/`、`node_modules/`、`dist/`、`shots/`、证书私钥 `*.key`、`.env` 文件。

## 5. 许可证说明

- 上游模型/量化/Strata/Bifrost/Liquid Glass UI/Paper Shaders 的版权与许可证归各自作者所有（详见 `README.md` 的“参考与致谢”及各项目仓库中的 `NOTICE` / `THIRD_PARTY_NOTICES.md`）。
- 本仓库目前只包含配置、说明和自测数据，未添加独立开源许可证；公开推送前请根据上游许可证选择并补充 `LICENSE`（上游参考仓库使用 Apache-2.0）。
