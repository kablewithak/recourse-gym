"""Loopback transport for G1 qualification; no trusted operations over HTTP."""
import argparse
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path

from pydantic import ValidationError

from recourse.engine import initialize, step


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--database", type=Path, required=True)
    args = parser.parse_args()
    args.database.parent.mkdir(parents=True, exist_ok=True)
    initialize(args.database)

    class Gateway(BaseHTTPRequestHandler):
        def respond(self, code: int, data: dict) -> None:
            payload = json.dumps(data).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def do_GET(self) -> None:
            self.respond(200, {"ready": True}) if self.path == "/" else self.respond(404, {"code": "NOT_FOUND"})

        def do_POST(self) -> None:
            if self.path != "/step":
                self.respond(404, {"code": "NOT_FOUND"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 65536:
                    raise ValueError("Invalid payload length")
                action = json.loads(self.rfile.read(length))
                result = step(args.database, action)
            except (ValidationError, ValueError, UnicodeError):
                self.respond(400, {"code": "INVALID_ACTION"})
                return
            self.respond(200, result.model_dump(mode="json"))

    with HTTPServer(("127.0.0.1", args.port), Gateway) as server:
        server.serve_forever()


if __name__ == "__main__":
    main()
