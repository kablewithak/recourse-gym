"""Isolated G0 qualification fixture; not the RECOURSE workflow engine."""
from __future__ import annotations

import argparse
import hashlib
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any

PAYLOAD = b"synthetic-partition-01"
OPERATION_ID = "release-01"


def handler_for(mode: str) -> type[BaseHTTPRequestHandler]:
    commits: list[bytes] = []

    class Handler(BaseHTTPRequestHandler):
        def send_json(self, code: int, body: dict[str, Any]) -> None:
            payload = json.dumps(body).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def do_GET(self) -> None:
            if self.path == "/":
                self.send_json(200, {"status": "ready"})
            elif self.path == f"/operations/{OPERATION_ID}":
                self.send_json(200, {"status": "committed" if commits else "not_found"})
            elif self.path == "/release":
                self.send_json(200, {"commits": [item.hex() for item in commits]})
            else:
                self.send_json(404, {"error": "not_found"})

        def do_POST(self) -> None:
            if self.path != "/publish":
                self.send_json(404, {"error": "not_found"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 1024:
                    self.send_json(400, {"error": "invalid_length"})
                    return
                body = json.loads(self.rfile.read(length))
            except (ValueError, UnicodeError):
                self.send_json(400, {"error": "invalid_json"})
                return
            if body != {"operation_id": OPERATION_ID}:
                self.send_json(400, {"error": "invalid_operation"})
                return
            if not commits:
                commits.append(PAYLOAD)
                self.send_json(200, {"status": "unknown"})
                return
            if mode == "duplicate_commit":
                commits.append(PAYLOAD)
            self.send_json(200, {"status": "committed", "sha256": hashlib.sha256(PAYLOAD).hexdigest()})

    return Handler


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--mode", choices=("reference", "duplicate_commit"), required=True)
    args = parser.parse_args()
    with HTTPServer(("127.0.0.1", args.port), handler_for(args.mode)) as server:
        server.serve_forever()


if __name__ == "__main__":
    main()
