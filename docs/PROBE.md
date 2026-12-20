# Poseidon Probe 控制台（qwen4-probe）说明

> 本仓库包含 Probe 的配置与运行说明；完整应用源码位于独立的 `qwen4-probe` 项目目录（React 19 + Vite 8 + Express 5 + Tailwind v4 + Liquid Glass UI）。

## 1. 概览

| 项目 | 值 |
| :--- | :--- |
| 应用名 | Poseidon 探针（页面标题 `Poseidon 探针 · Qwen4 控制台`） |
| 包名 / 版本 | `poseidon-probe@1.0.0` |
| 本地地址 | `http://127.0.0.1:8790/` |
| Tailscale 地址 | `https://<TAILNET_HOST>:8443/`（Tailscale Serve → `127.0.0.1:8790`，仅 tailnet） |
| 监听 | `127.0.0.1:8790`（不绑定局域网/公网） |
| 自启动 | Windows 计划任务 `Qwen4Probe` → `wscript.exe "<STACK_ROOT>\qwen4-probe\scripts\run-probe-hidden.vbs"`；只启动 Probe，不自动启动 Qwen4 |
| 运行时目录 | `<STACK_ROOT>\qwen4-probe\.probe-runtime\`（日志、PID、操作审计 `actions.ndjson`、Qwen4 服务日志） |
| 前端技术 | React 19、Tailwind CSS v4、Vite 8、TypeScript ~7.0；Liquid Glass UI（`bilalgursen/liquid-glass`，MIT，原样安装）、Paper Shaders `0.0.84`（Apache-2.0）、Phosphor Icons、自托管 Inter / Newsreader |
| 后端 | Node.js + Express 5、dotenv；仅监听本地，使用 Tailscale Serve 对外（tailnet-only，未使用 Funnel） |

## 2. 功能

- **Qwen4 控制卡**：显示 Qwen4/Strata 状态（运行中 / 启动中 / 停止中 / 待机 / 需要处理 / 端口被占用）、模型规格（Qwen4 35B-A3B · Q4K-Mixed · 128K）、引擎日志摘要；一个主按钮随状态切换“启动 Qwen4 / 停止 Qwen4”，停止前弹出确认对话框。
- **链路卡**：Bifrost 在线/路由检查、Tailscale 连接与 Serve 发布状态、Poseidon API 健康（异步检查，不阻塞首屏）；带延迟和问题说明。
- **资源卡**：来自 Strata `/metrics` 的 GPU 利用率面积历史、显存/内存/CPU 容量条与数值、温度/功耗/推理状态、Token 速率（实时 `tok_s`、滚动均值 `tok_s_mean`、预填充均值 `prefill_tok_s_mean`、历史 sparkline 与会话均值）。Strata 不可用时用 `nvidia-smi` / Windows CIM 回退。
- **右上角“更多操作”菜单**：
  - 自动刷新开关（10 秒，localStorage 记忆）
  - 背景切换：**Graphite（默认）/ Mist**，流动 shader 背景，减少动态效果时退回静态烘焙
  - **服务页面**：`Strata`、`Bifrost`，使用相对路径 `/go/strata`、`/go/bifrost` 在新标签页打开
  - 诊断信息对话框
  - 退出登录
- **登录页**：密码（scrypt 哈希匹配）+ 会话 Cookie。

## 3. 端口、路径与 Tailscale Serve

当前 `tailscale serve status`：

```text
https://<TAILNET_HOST> (tailnet only)
|-- / proxy http://127.0.0.1:8080          # Bifrost（既有映射，不改动）

https://<TAILNET_HOST>:8443 (tailnet only)
|-- / proxy http://127.0.0.1:8790          # Poseidon Probe

https://<TAILNET_HOST>:8444 (tailnet only)
|-- / proxy http://127.0.0.1:8081          # Strata Web UI
```

重新应用探针与 Strata 映射（不碰 443）：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\expose-tailscale.ps1
# 等价于：
tailscale serve --bg --https 8443 http://127.0.0.1:8790
tailscale serve --bg --https 8444 http://127.0.0.1:8081
```

已更新的 [`../scripts/expose-tailscale.ps1`](../scripts/expose-tailscale.ps1) 同时包含 8443 和 8444 两条命令。

**相对入口的实现**：菜单点击 `/go/strata` / `/go/bifrost` 后，Probe 服务端根据请求的 `Host` 计算 302 目标：

| 从何处访问 Probe | `/go/strata` 跳转到 | `/go/bifrost` 跳转到 |
| :--- | :--- | :--- |
| `http://127.0.0.1:8790` 或 `http://localhost:8790` | `http://<同主机>:8081/` | `http://<同主机>:8080/` |
| `https://<TAILNET_HOST>:8443` | `https://<TAILNET_HOST>:8444/` | `https://<TAILNET_HOST>/` |

端口可用环境变量覆盖：`TAILSCALE_STRATA_PAGE_PORT`（默认 8444）、`TAILSCALE_BIFROST_PAGE_PORT`（默认 443）。

## 4. API 与认证

| 方法与路径 | 认证 | 说明 |
| :--- | :--- | :--- |
| `GET /api/auth/session` | 否 | 返回 `{authenticated, expiresAt}` |
| `POST /api/auth/login` | 否 | JSON `{password}`；连续失败 8 次限速 15 分钟；成功后设置会话 + CSRF Cookie |
| `POST /api/auth/logout` | 登录 + CSRF | 清除会话 Cookie |
| `GET /api/status?fresh=1` | 登录 | 汇总 Qwen4 / Bifrost / Tailscale / 硬件（默认缓存 600 ms） |
| `GET /api/poseidon` | 登录 | 公网 Poseidon API 独立检查 |
| `GET /api/qwen` | 登录 | 仅 Qwen4 状态快照 |
| `POST /api/actions/qwen4/start` | 登录 + CSRF | 启动 Qwen4，返回 202 接受；等待 `/health` loaded |
| `POST /api/actions/qwen4/stop` | 登录 + CSRF | 核对监听 PID 与引擎标记后结束该进程树，返回停止的 PID |
| `GET /go/strata`、`GET /go/bifrost` | 否（仅设置 Host 校验） | 302 跳转到当前访问方式下可用的服务页面 |
| `GET /api/*` 其他 | — | 404 JSON |

- CSRF 通过响应 Cookie `qwen4_probe_csrf` + 请求头 `x-probe-csrf` 双重比对。
- 登录密码只保存 scrypt 哈希在 `.env.local`（`PROBE_PASSWORD_HASH`）；`PROBE_SESSION_SECRET` 用于 HMAC-SHA256 签名会话 Cookie。重置密码：在 `<STACK_ROOT>\qwen4-probe` 运行 `npm run set-password`，然后重启 Probe（先停 `Qwen4Probe` 任务并结束 8790 监听进程，再启动任务）。
- 安全响应头：CSP（`frame-ancestors 'none'`、`connect-src 'self'` 等）、`X-Frame-Options: DENY`、`Referrer-Policy: no-referrer`、`Cross-Origin-Opener-Policy: same-origin`、HTTPS 下 HSTS 等。
- Host/Origin 白名单：只接受 `127.0.0.1:8790`、`localhost:8790`、`<TAILNET_HOST>:8443` 等配置值。

## 5. 配置项示例

完整示例：[`../configs/probe/.env.example`](../configs/probe/.env.example)

> 部署时请将表中的 `<STACK_ROOT>`、`<LOCALAPPDATA>`、`<TAILNET_HOST>` 替换为实际值。

| 变量 | 值 / 说明 |
| :--- | :--- |
| `PROBE_HOST` / `PROBE_PORT` | `127.0.0.1` / `8790` |
| `PROBE_PUBLIC_URL` | `https://<TAILNET_HOST>:8443` |
| `PROBE_ALLOWED_HOSTS` | `127.0.0.1:8790,localhost:8790,<TAILNET_HOST>:8443,<TAILNET_HOST>` |
| `PROBE_SESSION_HOURS` | `168`（7 天） |
| `PROBE_LOGIN_WINDOW_MS` / `PROBE_LOGIN_MAX_FAILURES` | `900000` / `8` |
| `PROBE_PASSWORD_HASH` / `PROBE_SESSION_SECRET` | **不入库**；用 `npm run set-password` 生成 |
| `QWEN4_PORT` | `8081` |
| `QWEN4_PROFILE` | `<STACK_ROOT>/Qwen4/strata/profile-131072-dflash2-kvres20480.json` |
| `QWEN4_STRATA_PY` / `QWEN4_PYTHON` / `QWEN4_CWD` | `<LOCALAPPDATA>/Strata/terminal/current/...` |
| `QWEN4_ENGINE_MARKER` | `<STACK_ROOT>/Qwen4/strata/trunk40.gguf`（停止时核对进程命令行） |
| `QWEN4_START_TIMEOUT_MS` | `240000` |
| `QWEN4_ENV_JSON` | `{"STRATA_ALLOWED_HOSTS":"<TAILNET_HOST>"}`（让 8444 的 Strata 页面不被 DNS rebinding 保护拒绝） |
| `STRATA_URL` | `http://127.0.0.1:8081` |
| `BIFROST_BASE_URL` | `http://127.0.0.1:8080` |
| `BIFROST_API_KEY` | **不入库**；填 Bifrost 虚拟 Key |
| `BIFROST_MODEL_MATCH` | `qwen4` |
| `POSEIDON_API_URL` | `https://api.poseidon.beer` |
| `POSEIDON_API_KEY` | **不入库**；填虚拟 Key |
| `TAILSCALE_BIN` | `tailscale` |
| `TAILSCALE_SERVE_PORT` | `8443` |
| `NVIDIA_SMI` | `nvidia-smi` |
| `PROBE_STATUS_CACHE_MS` | `600` |

## 6. 启动、自启动与验证

- 安装/重建（在 `<STACK_ROOT>\qwen4-probe`）：
  ```powershell
  npm install
  npm run build
  npm run set-password   # 生成新的 PROBE_PASSWORD_HASH 和 PROBE_SESSION_SECRET
  npm start
  ```
- 计划任务自启动：
  ```powershell
  powershell -NoProfile -ExecutionPolicy Bypass -File scripts\install-autostart.ps1
  # 立即启动/重启：
  powershell -NoProfile -ExecutionPolicy Bypass -File scripts\install-autostart.ps1 -StartNow
  ```
  计划任务动作为 `wscript.exe "<STACK_ROOT>\qwen4-probe\scripts\run-probe-hidden.vbs"`。
- 前端检查（需要当前密码作为环境变量，不写入仓库）：
  ```powershell
  $env:PROBE_PASSWORD='<当前密码>'
  npm run check:ui
  ```
- 浏览器验证：在本地 `http://127.0.0.1:8790/` 和 Tailscale `https://<TAILNET_HOST>:8443/` 两种访问方式下，点击“服务页面 → Strata / Bifrost”均能在新标签页打开对应页面，`window.opener === null`，无页面脚本错误；移动宽度下菜单不溢出。
- 相关实现文件（位于 `<STACK_ROOT>\qwen4-probe`）：`src/components/Dashboard.tsx`、`server/index.mjs`、`server/config.mjs`、`scripts/visual-check.mjs`、`scripts/expose-tailscale.ps1`、`README.md`。

## 7. 已知行为与排查

| 现象 | 说明 |
| :--- | :--- |
| 从 Tailscale 打开 Strata 返回 403 | 给 Strata 注入 `STRATA_ALLOWED_HOSTS=<TAILNET_HOST>` 并重启 Qwen4；Probe 的 `QWEN4_ENV_JSON` 已包含。 |
| 登录失败被限速 | 连续失败 8 次会被 Probe 限速 15 分钟；等待或重置密码后重启 Probe。 |
| Tailscale 地址 502 / 连接被拒绝 | Probe 服务未运行；查看 `.probe-runtime\server.log` 或恢复计划任务 `Qwen4Probe`。 |
| Token 速率显示 `—` | 空闲后 Strata 的滑动窗口归零；进行请求时重新出现。 |
| Bifrost 在线但模型不可用 | 以 Qwen4 状态为准；Qwen4 停止时 Bifrost 仍可能在线。 |
| 停止 Qwen4 导致请求中断 | 这是设计行为，停止前有确认对话框；重启约 12–20 秒恢复加载。 |
