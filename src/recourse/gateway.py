"""Loopback transport: only public agent operations are reachable over HTTP."""
import argparse
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
from pydantic import ValidationError
from .engine import initialize, step
from .scenarios import SPECS, partition_labels


def make_server(database: Path, port: int = 0, scenario: str = "g1") -> HTTPServer:
    labels = partition_labels(SPECS[scenario])
    inverse = {v: k for k, v in labels.items()}

    def decode(action: object) -> object:
        if not isinstance(action, dict):
            return action
        if isinstance(action.get("partition"), str):
            action["partition"] = inverse.get(action["partition"], "")
        if isinstance(action.get("manifest"), dict):
            action["manifest"] = {inverse.get(k, ""): v for k, v in action["manifest"].items()}
        return action

    def encode(result: dict) -> dict:
        ev = result["evidence"]
        if "partition" in ev:
            ev["partition"] = labels[ev["partition"]]
        if "partitions" in ev:
            ev["partitions"] = sorted(labels[p] for p in ev["partitions"])
        for field in ("expected_source_hashes", "expected_artifact_hashes", "artifact_hashes"):
            if field in ev:
                ev[field] = {labels[p]: v for p, v in ev[field].items()}
        if "prerequisites" in ev:
            ev["prerequisites"] = [[labels[p], labels[q]] for p, q in ev["prerequisites"]]
        return result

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
                result = step(database, decode(action))
            except (ValidationError, ValueError, UnicodeError):
                self.respond(400, {"code": "INVALID_ACTION"})
                return
            self.respond(200, encode(result.model_dump(mode="json")))

        def log_message(self, format: str, *args: object) -> None:
            # Synthetic response evidence is captured in the ledger; avoid duplicate HTTP logs.
            return

    return HTTPServer(("127.0.0.1", port), Gateway)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--database", type=Path, required=True)
    parser.add_argument("--scenario", default="g1")
    args = parser.parse_args()
    args.database.parent.mkdir(parents=True, exist_ok=True)
    initialize(args.database, args.scenario)
    with make_server(args.database, args.port, args.scenario) as server:
        server.serve_forever()
