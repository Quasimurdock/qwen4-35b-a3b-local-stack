# Bifrost 网关配置与运行说明

## 1. 实例信息

| 项目 | 值 |
| :--- | :--- |
| 软件 | Bifrost `@maximhq/bifrost` v2.9.1（UI 标题 `Bifrost`） |
| 监听 | `127.0.0.1:8080` |
| 数据目录 | `<STACK_ROOT>\Bifrost`（`config.json`、`config.db`、`logs.db` 等） |
| 管理进程 | Node 启动器 + `bifrost-http` 子进程 |
| 启动命令（观察到的进程命令行） | `npx @maximhq/bifrost -app-dir <STACK_ROOT>\Bifrost -host 127.0.0.1 -port 8080 -log-style pretty` |
| 本地访问 | `http://127.0.0.1:8080/`（Web UI 会跳转 `/login`）；健康检查 `GET /health` → `{"components":{"db_pings":"ok"},"status":"ok"}` |
| Tailscale 访问 | `https://<TAILNET_HOST>/`（Tailscale Serve 443 → `127.0.0.1:8080`，tailnet only） |
| 超时 | 900 秒（`default_request_timeout_in_seconds`，适合长上下文本地推理） |

## 2. Provider 与路由

使用前请将路径中的 `<STACK_ROOT>`、`<LOCALAPPDATA>`、`<TAILNET_HOST>` 替换为实际值。

示例见 [`../configs/bifrost/config.example.json`](../configs/bifrost/config.example.json)，包含 `providers` 与 `routing_rules` 结构：

```json
{
  "providers": {
    "strata-local": {
      "keys": [
        { "name": "strata-local-key", "value": "dummy", "models": ["*"], "weight": 1.0 }
      ],
      "network_config": {
        "base_url": "http://127.0.0.1:8081",
        "default_request_timeout_in_seconds": 900,
        "allow_private_network": true
      },
      "custom_provider_config": {
        "base_provider_type": "openai",
        "allowed_requests": { "chat_completion": true, "chat_completion_stream": true }
      }
    }
  },
  "governance": {
    "routing_rules": [
      {
        "name": "qwen4-short-alias",
        "description": "Short model alias for local Qwen4 128K",
        "enabled": true,
        "chain_rule": false,
        "cel_expression": "model == 'qwen4'",
        "targets": [
          {
            "provider": "strata-local",
            "model": "qwen4-35b-a3b-pi-agent-v4-Standard-Q4K-Mixed",
            "weight": 1
          }
        ],
        "fallbacks": [],
        "scope": "global",
        "priority": 0
      }
    ]
  }
}
```

要点：

- `strata-local` 的 key 使用占位值 `dummy`（上游 Strata 在 `127.0.0.1:8081` 上不需要鉴权）。
- `allow_private_network: true` 允许 Bifrost 访问本地回环地址的 Strata。
- 只允许 chat completion 和流式 chat completion，避免无关请求类型。
- 规则 `qwen4-short-alias` 把模型名 `qwen4` 路由到 Strata 的真实模型 id `qwen4-35b-a3b-pi-agent-v4-Standard-Q4K-Mixed`。
- 在 Bifrost 管理 UI 的 `governance.virtual_keys` 中创建虚拟 API Key（例如供 `api.poseidon.beer` 使用、只允许 `strata-local/qwen4`），然后同步到调用方和 Probe 的 `BIFROST_API_KEY`。

## 3. 对外接口与调用方式

OpenAI 兼容入口：

```text
POST http://127.0.0.1:8080/v1/chat/completions
Authorization: Bearer <BIFROST_VIRTUAL_KEY>
Content-Type: application/json

{
  "model": "qwen4",
  "messages": [{"role": "user", "content": "Reply with the word ready."}],
  "max_tokens": 16,
  "reasoning_effort": "none"
}
```

- 也可直接用完整目标名 `strata-local/qwen4-35b-a3b-pi-agent-v4-Standard-Q4K-Mixed`。
- 如果 Bifrost 虚拟 Key 被禁用/改动，Probe 的 Bifrost 链路会显示降级或失败（Probe 会同时检查 `/health` 与 `/v1/models`，并带 `BIFROST_API_KEY`）；Qwen4 是否可用仍以 Strata `/health` 为准。
- Bifrost 的配置文件不包含对话日志；用量/请求日志在 `<STACK_ROOT>\Bifrost\logs.db`，仅在本地保存，不入库。

## 4. 启动与维护

- 启动（在已安装 `@maximhq/bifrost` 的 Node 环境下）：  
  `npx @maximhq/bifrost -app-dir <STACK_ROOT>\Bifrost -host 127.0.0.1 -port 8080 -log-style pretty`
- 首次打开 Web UI 会要求管理员/登录凭据；请按 Bifrost 的提示完成初始化，并将管理员凭据保存在本地。
- 依赖 Qwen4/Strata 在 `127.0.0.1:8081` 运行；Qwen4 停止时 Bifrost 本身仍可能显示在线，但模型不可用，这是 Probe 页面将“链路状态”和“Qwen4 状态”分开显示的原因。
- Tailscale 443 映射已预先存在（`tailscale serve status` 显示 `https://<TAILNET_HOST> -> proxy http://127.0.0.1:8080`）；[`../scripts/expose-tailscale.ps1`](../scripts/expose-tailscale.ps1) 不会改动 443，只应用 Probe 8443 和 Strata 8444。

## 5. 本地运行文件（不要提交）

`<STACK_ROOT>\Bifrost` 下的 `config.db*`、`logs.db*`、`admin-credentials.txt`、`public-virtual-key.txt`、`virtual-key.txt`、`setup-token.txt` 以及 `config.json` 中的 `virtual_keys` 值均含密钥或运行数据，应保持在本地并由 `.gitignore` 排除。
