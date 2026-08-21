# Multi-Agent DeepSeek: Troubleshooting

## Symptom -> Cause -> Fix

| Symptom | Cause | Fix |
|---|---|---|
| Spawn fails because the role/profile is missing | Bundled default profile was never installed or was removed | Run `python scripts/install_agents.py --check`; if missing, run `python scripts/install_agents.py`, restart Codex if a new role was added, and retry once |
| Child replies "no task" / standby | 8787 proxy not running, or Codex still points at api.deepseek.com directly | Start `start_proxy.bat`; confirm `base_url = "http://127.0.0.1:8787/"` in `~/.codex/config.toml`; restart Codex |
| `invalid_request_error`: backend rejects the model | Explicit `model` override with an unsupported value (e.g. gpt-5.6-*, or any non-DeepSeek slug) | Omit `model` (agent files set the role's model) or pass one of `"deepseek-v4-flash"` / `"deepseek-v4-pro"` / `"deepseek-v4-flash-vision-exp"` |
| Child recursively spawns more agents | `fork_turns="all"` inherited root identity | Use `fork_turns="none"`; interrupt the runaway child with `interrupt_agent` |
| Proxy returns 502 / 503 | Proxy up but upstream unreachable; or test client routed localhost through the system proxy | Proxy connects direct to api.deepseek.com with a system-proxy fallback; keep v2rayN only for git/GitHub. For local tests, bypass HTTP_PROXY (e.g. `ProxyHandler({})`) |
| OpenAI parent -> DeepSeek child | Parent sends real ciphertext a local proxy cannot decrypt | Unsupported locally; wait for upstream fix (openai/codex#36586) |
| Wrong `Content-Length` suspicion | Not a real issue: the proxy strips and recomputes the header from the transformed body | No action |

## Verified environment

- Codex bundled CLI 0.147.0-alpha.1.2, DeepSeek official setup (`wire_api = "responses"`), `models.json` with `multi_agent_version = "v2"`. `deepseek-v4-flash`, `deepseek-v4-pro`, and `deepseek-v4-flash-vision-exp` are all supported.
- `spawn_agent` and `followup_task` delivery verified end-to-end with nonce echoes.
- Prompt caching unaffected: recent turns show `cached_input_tokens=14208 / non_cached=50`.

## Reverting the proxy

Restore direct DeepSeek access by changing `base_url` in `~/.codex/config.toml` back to `https://api.deepseek.com/` (backup: `config.toml.bak-20260806` in the deliverable folder), then restart Codex.
