# Codex × 第三方模型多 Agent 协作修复

> 日期：2026-08-06（2026-08-21 更新）
> 环境：Codex Desktop（bundled CLI 0.147.0-alpha.1.2），DeepSeek V4（第三方模型）（deepseek-v4-flash / deepseek-v4-pro / deepseek-v4-flash-vision-exp，wire_api=responses）

> 可用模型（均支持 `multi_agent_version = "v2"`，可作子 Agent）：
> - `deepseek-v4-flash`：文本，推理等级 `low` / `high` / `max`
> - `deepseek-v4-pro`：文本，推理等级 `low` / `high` / `max`
> - `deepseek-v4-flash-vision-exp`：文本 + 图像，推理等级 `low` / `high` / `max`
> 角色分工（`~/.codex/agents/`）：Explorer / Reviewer → `deepseek-v4-pro`（规划/评审），Executor → `deepseek-v4-flash`（执行），default → `deepseek-v4-flash`（守卫），Vision → `deepseek-v4-flash-vision-exp`（图像）

## 1. 背景与问题

目标是在 Codex 中使用多 Agent 协作（`spawn_agent` / `followup_task` / `send_message`），模型后端为 DeepSeek（通过官方一键脚本接入）。

实测发现的问题：

- 子 Agent 能正常创建、模型正确，但**收不到任务内容**，只会回复“没有任务 / 待命”这类话术；
- `followup_task` 向已存在的子 Agent 传话同样无效；
- 与消息语言、fork_turns、模型选择无关；
- 继承全部上下文（`fork_turns="all"`）会让子 Agent 把自己当成根 Agent，出现**递归嵌套**，必须避免。

## 2. 根因

### 2.1 传话消息使用了 OpenAI 内部格式

Codex 的 MultiAgent V2 在给子 Agent 传任务时，请求体里携带的是 `agent_message` 输入项，任务正文放在 `encrypted_content` 内容块中：

```json
{
  "type": "agent_message",
  "author": "/root",
  "recipient": "/root/child",
  "content": [
    {
      "type": "input_text",
      "text": "Message Type: NEW_TASK\nTask name: /root/child\nSender: /root\nPayload:\n"
    },
    {
      "type": "encrypted_content",
      "encrypted_content": "你的任务内容……"
    }
  ]
}
```

可见的 `Payload:` 是空的，真正的任务在 `encrypted_content` 里。

### 2.2 DeepSeek 不识别该格式

- `encrypted_content` 不是 Responses API 的公开内容类型（公开类型只有 `input_text` / `output_text` / `input_image` / `input_file`），它是 OpenAI 内部扩展，由 OpenAI 服务端负责解密；
- DeepSeek 的 Responses 实现只接受 `message`、`function_call`、`function_call_output`、`reasoning`、`web_search_call` 这几类输入项，**`agent_message` 整项被丢弃**；
- 结果：子 Agent 模型只能看到空的任务信封（`Payload:` 为空），认为“没有收到任务”。

即使把 `encrypted_content` 折叠成明文 `input_text`，只要外层还是 `agent_message`，DeepSeek 依然会丢弃整项——**必须把整个 `agent_message` 项改写成普通 `user` 消息**。

### 2.3 官方状态

这是已知问题，官方至今未修复（均为 open 状态，最后更新 2026-08-06）：

- openai/codex#36586：Subagent task payload invisible to custom non-OpenAI providers (DeepSeek)
- openai/codex#34833：MultiAgentV2 cross-provider subagent cannot consume encrypted task assignment
- openai/codex#36376：OpenAI parent still sends encrypted V2 task to non-OpenAI child

## 3. 解决方案：本地透明转换代理

在 Codex 与 DeepSeek 之间加一个本地转发代理（监听 `127.0.0.1:8787`），转发前对请求体做一次格式改写：

```
Codex（主/子 Agent）
    │ POST /responses（Responses 协议，SSE 流式）
    ▼
127.0.0.1:8787 本地代理（proxy.py）
    │ 改写 agent_message → message(user)；encrypted_content → input_text
    ▼
api.deepseek.com（Responses 协议）
```

改写规则（仅对包含 `agent_message` 的请求生效）：

| 原内容 | 改写后 |
|---|---|
| `agent_message` 输入项 | `message`（`role: "user"`）输入项 |
| `encrypted_content` 内容块 | `input_text` 内容块 |

其他请求（普通对话、工具调用、`/models` 等）**原样透传**，认证头、SSE 流式、函数调用、reasoning 均不受影响。

## 4. 实际改动

### 4.1 配置文件

`~/.codex/config.toml` 中只改了一处：

```toml
[model_providers.deepseek]
base_url = "https://api.deepseek.com/"   # 原值（官方脚本）
base_url = "http://127.0.0.1:8787/"      # 新值（指向本地代理）
wire_api = "responses"                   # 未改动
```

其余配置（模型、provider、认证、models.json）与 DeepSeek 官方一键脚本（`irm https://cdn.deepseek.com/api-docs/codex-deepseek-setup-en.ps1 | iex`）的产物完全一致。

改动前配置备份：`config.toml.bak-20260806`。

### 4.2 新增文件

| 文件 | 作用 |
|---|---|
| `proxy.py` | 本地转换代理（Python 标准库实现，无第三方依赖） |
| `start_proxy.bat` | 一键启动代理 |

### 4.3 使用步骤

1. 修改config.toml到与`proxy.py`一致的端口
2. 询问用户所使用的模型
   - 可选：`deepseek-v4-flash`（执行，快）、`deepseek-v4-pro`（规划/评审，能力更强）、`deepseek-v4-flash-vision-exp`（图像输入）
3. 确认proxy.py返回的json格式模型可识别，不可识别请更改
4. 确认proxy.py指向的url是对应模型的api链接
5. 双击 `start_proxy.bat`（或终端运行 `python proxy.py`），保持窗口运行；
6. 重启 Codex（配置在启动时读取）；
7. 创建子 Agent 时使用：
   - `agent_type = "worker"`
   - `model = "用户所用的第三方模型"`（如 `deepseek-v4-flash` / `deepseek-v4-pro` / `deepseek-v4-flash-vision-exp`）
   - `fork_turns = "none"`
   （默认角色会被强制为 gpt-5.6-terra 而报错；`fork_turns="all"` 会导致递归嵌套，均不可用）

### 4.4 验证结果

- `spawn_agent` 传任务 `RELAY-OK` → 子 Agent 准确回复 `RELAY-OK` ✅
- `followup_task` 传任务 `RELAY-OK-B` → 子 Agent 准确回复 `RELAY-OK-B` ✅
- SSE 流式透传正常（`response.created` → `response.completed` 完整事件链）✅
- 缓存命中不受影响：代理启用后主线程请求 `cached=14208 / non_cached=50`，前缀缓存正常生效 ✅

## 5. 注意事项

- **重启 Codex 前必须先启动代理**，否则 第三方模型整个通道不可用；回滚只需把 `base_url` 改回 `https://api.deepseek.com/` 或恢复备份；
- 缓存行为与官方直连一致：普通请求 body 一字不改，端点、模型、前缀内容都没变；改写只发生在子 Agent 任务请求的输入尾部，共享前缀不变；
- 已知无解场景：**OpenAI 官方模型做父 Agent、第三方模型做子 Agent** 时，父 Agent 发出的是真密文，本地代理无法解密，需等官方修复；
- 默认角色随 skill 打包：`~/.codex/agents/` 下的 `default` / `Executor` / `Explorer` / `Reviewer` / `Vision` 是 skill 自带的默认角色。首次使用本 skill 时用 `python scripts/install_agents.py --check` 检查一次（只读，不写），仅在检查到缺失、或调用报“角色缺失”错误时才运行 `python scripts/install_agents.py` 补装（不会覆盖已有角色）；你也可以在 `~/.codex/agents/<name>.toml` 新增自定义角色，并用 `agent_type = "<name>"` 路由，Routing 并非固定清单。
- 官方修复后，把 `base_url` 改回直连即可移除代理，无需其他清理。

## 6. 相关引用

- DeepSeek 官方 Codex 接入脚本：`https://cdn.deepseek.com/api-docs/codex-deepseek-setup-en.ps1`
- openai/codex#36586、#34833、#36376（上游未修复）
- 社区同类方案：CCanxue/codex-deepseek-subagent-fix、asnndpro/Codex-DeepSeek-Subagent、Utopia-V/codex-deepseek-subagent
