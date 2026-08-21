"""Health check for the local 8787 Codex -> DeepSeek Responses proxy.

Usage: python check_proxy.py
Exits 0 when the proxy is reachable and all DeepSeek models
(deepseek-v4-flash, deepseek-v4-pro, deepseek-v4-flash-vision-exp) are available.
"""

import json
import os
import re
import sys
import urllib.request

PROXY = "http://127.0.0.1:8787"


def load_token():
    codex_home = os.environ.get("CODEX_HOME") or os.path.join(
        os.path.expanduser("~"), ".codex"
    )
    cfg = os.path.join(codex_home, "config.toml")
    with open(cfg, encoding="utf-8") as f:
        text = f.read()
    try:
        import tomllib

        return tomllib.loads(text)["model_providers"]["deepseek"][
            "experimental_bearer_token"
        ]
    except Exception:
        m = re.search(
            r'(?m)^experimental_bearer_token\s*=\s*["\']([^"\']+)["\']', text
        )
        return m.group(1) if m else None


def main():
    try:
        token = load_token()
        if not token:
            print("no bearer token found in", os.environ.get("CODEX_HOME") or "~/.codex")
            return 1
        req = urllib.request.Request(
            PROXY + "/models",
            headers={"Authorization": "Bearer " + token},
        )
        # Localhost only: bypass any system HTTP(S)_PROXY.
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if not isinstance(data.get("data"), list):
            print("unexpected /models response structure:", data)
            return 1
        models = [item.get("id") for item in data.get("data", [])]
        required = ("deepseek-v4-flash", "deepseek-v4-pro", "deepseek-v4-flash-vision-exp")
        missing = [m for m in required if m not in models]
        if missing:
            print("proxy OK, but missing models:", ", ".join(missing), "from:", models)
            return 1
        print("proxy OK: deepseek-v4-flash, deepseek-v4-pro, deepseek-v4-flash-vision-exp available")
        return 0
    except Exception as e:
        print("proxy check FAILED:", type(e).__name__, e)
        return 1


if __name__ == "__main__":
    sys.exit(main())
