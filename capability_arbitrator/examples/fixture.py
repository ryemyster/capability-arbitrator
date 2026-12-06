"""
Purpose: Provides an explicitly fake compatible endpoint for offline adoption checks.
Why it exists: The real SDK/tool loop should be testable without accounts or charges.
How it works: Serves synthetic replies and usage over loopback; never runs a model.
"""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from typing import Any


def _fixture_message(payload: dict[str, Any]) -> dict[str, Any]:
    """Exercise Scout JSON, real SDK tool dispatch, and a final structured answer."""
    messages = payload["messages"]
    if "response_format" in payload:
        data = json.loads(messages[-1]["content"])
        choice = {
            "capability_id": data["eligible"][0]["capability_id"],
            "confidence": 0.99,
            "rationale": "Offline fixture selection; no model inference.",
        }
        return {"role": "assistant", "content": json.dumps(choice)}
    tool_outputs = [m for m in messages if m["role"] == "tool"]
    if tool_outputs:
        return {"role": "assistant", "content": tool_outputs[-1]["content"]}
    return {
        "role": "assistant",
        "content": None,
        "tool_calls": [
            {
                "id": "fixture-tool-1",
                "type": "function",
                "function": {"name": "search_repository", "arguments": "{}"},
            }
        ],
    }


class OfflineEndpoint:
    """Only an explicit --offline run uses this synthetic backend."""

    def __init__(self) -> None:
        self.requests: list[dict[str, Any]] = []
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                payload = json.loads(
                    self.rfile.read(int(self.headers["Content-Length"]))
                )
                owner.requests.append(payload)
                message = _fixture_message(payload)
                response = {
                    "id": f"fixture-{len(owner.requests)}",
                    "object": "chat.completion",
                    "created": 0,
                    "model": payload["model"],
                    "choices": [
                        {
                            "index": 0,
                            "message": message,
                            "finish_reason": "tool_calls"
                            if "tool_calls" in message
                            else "stop",
                        }
                    ],
                    "usage": {
                        "prompt_tokens": 100,
                        "completion_tokens": 20,
                        "total_tokens": 120,
                        "cost": 0.001,
                        "prompt_tokens_details": {"cached_tokens": 20},
                        "completion_tokens_details": {"reasoning_tokens": 5},
                    },
                }
                body = json.dumps(response).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, format: str, *args: Any) -> None:
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = Thread(target=self.server.serve_forever, daemon=True)

    def __enter__(self) -> "OfflineEndpoint":
        self.thread.start()
        return self

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.server.server_port}/v1"

    def __exit__(self, *args: Any) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)
