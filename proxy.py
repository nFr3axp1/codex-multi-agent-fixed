"""Local transparent proxy for Codex -> DeepSeek Responses API.

Fixes MultiAgentV2 subagent task delivery:
  - input item type "agent_message"      -> "message" (role: "user")
  - content part type "encrypted_content" -> "input_text"
Everything else is forwarded untouched (including SSE streaming).

Standalone usage:
  python proxy.py [port] [upstream]
Defaults: port 8787, upstream https://api.deepseek.com
"""

import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener, urlopen

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8787
UPSTREAM = sys.argv[2] if len(sys.argv) > 2 else "https://api.deepseek.com"
# Guard against pathological request sizes (default: 64 MB).
MAX_BODY_BYTES = int(os.environ.get("CODEX_PROXY_MAX_BODY_MB", "64")) * 1024 * 1024

# DeepSeek is a domestic API: connect directly by default (no v2rayN needed).
_direct_opener = build_opener(ProxyHandler({}))
# Fallback that honors HTTP(S)_PROXY, used only if the direct connection fails.
_proxy_opener = build_opener()


def transform_body(raw):
    """Returns (payload, changed_count). Unparseable input passes through unchanged."""
    try:
        body = json.loads(raw)
    except Exception:
        return raw, 0
    if not isinstance(body, dict) or not isinstance(body.get("input"), list):
        return raw, 0

    changed = 0
    def unwrap(content):
        nonlocal changed
        if not isinstance(content, list):
            return content
        out = []
        for c in content:
            if isinstance(c, dict) and c.get("type") == "encrypted_content":
                value = c.get("encrypted_content")
                if isinstance(value, str):
                    out.append({"type": "input_text", "text": value})
                else:
                    # Non-string payload: serialize it so the model can still see it.
                    out.append(
                        {
                            "type": "input_text",
                            "text": json.dumps(value, ensure_ascii=False),
                        }
                    )
                changed += 1
            else:
                out.append(c)
        return out

    new_input = []
    for item in body["input"]:
        if isinstance(item, dict) and item.get("type") == "agent_message":
            changed += 1
            new_item = {"type": "message", "role": "user"}
            if item.get("id"):
                new_item["id"] = item["id"]
            new_item["content"] = unwrap(item.get("content"))
            new_input.append(new_item)
        else:
            if isinstance(item, dict) and isinstance(item.get("content"), list):
                item["content"] = unwrap(item["content"])
            new_input.append(item)
    body["input"] = new_input
    return json.dumps(body, ensure_ascii=False), changed


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def _handle(self):
        raw_len = int(self.headers.get("Content-Length") or 0)
        if raw_len > MAX_BODY_BYTES:
            self.send_response(413)
            self.send_header("Content-Type", "text/plain")
            self.end_headers()
            self.wfile.write(f"request body too large ({raw_len} bytes)".encode("utf-8"))
            return
        raw = self.rfile.read(raw_len).decode("utf-8", "replace") if raw_len else ""
        body, changed = transform_body(raw) if raw else (raw, 0)

        headers = {}
        for k, v in self.headers.items():
            if k.lower() in (
                "host",
                "content-length",
                "connection",
                "proxy-connection",
                "transfer-encoding",
                "accept-encoding",
            ):
                continue
            headers[k] = v

        payload = body.encode("utf-8") if body is not None else None
        if payload is not None:
            # Always recompute from the (possibly transformed) body.
            headers["content-length"] = str(len(payload))
        req = Request(
            UPSTREAM + self.path,
            data=payload,
            method=self.command,
            headers=headers,
        )
        try:
            try:
                resp = _direct_opener.open(req, timeout=600)
            except URLError:
                # Direct connection failed; try the configured proxy (e.g. v2rayN).
                resp = _proxy_opener.open(req, timeout=600)
            print(
                f"{self.command} {self.path} -> {resp.status} (transformed items: {changed})",
                flush=True,
            )
            self.send_response(resp.status)
            for k, v in resp.headers.items():
                if k.lower() in ("transfer-encoding", "connection"):
                    continue
                self.send_header(k, v)
            self.end_headers()
            while True:
                chunk = resp.read(65536)
                if not chunk:
                    break
                self.wfile.write(chunk)
                self.wfile.flush()
        except HTTPError as e:
            self.send_response(e.code)
            self.send_header("Content-Type", "text/plain")
            self.end_headers()
            self.wfile.write(e.read())
        except Exception as e:
            self.send_response(502)
            self.send_header("Content-Type", "text/plain")
            self.end_headers()
            self.wfile.write(f"proxy error: {type(e).__name__}: {e}".encode("utf-8"))

    do_GET = do_POST = do_PUT = do_DELETE = _handle

    def log_message(self, *args):
        pass


def serve(port=PORT, upstream=UPSTREAM):
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    srv.serve_forever()


if __name__ == "__main__":
    print(
        f"codex-agent-proxy listening on http://127.0.0.1:{PORT} -> {UPSTREAM}",
        flush=True,
    )
    serve()
