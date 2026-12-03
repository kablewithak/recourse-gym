"""Trusted CLI for deterministic local G1 qualification."""
import argparse
import json
from pathlib import Path

from .trusted import replay_check, verify


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["verify", "replay-check"])
    parser.add_argument("database", type=Path)
    args = parser.parse_args()
    result = verify(args.database) if args.command == "verify" else replay_check(args.database)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
