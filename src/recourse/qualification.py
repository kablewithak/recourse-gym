"""Trusted CLI for deterministic local qualification."""
import argparse
import json
from pathlib import Path
from .bank import qualify
from .trusted import replay_check, verify


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["verify", "replay-check", "bank"])
    parser.add_argument("path", type=Path)
    args = parser.parse_args()
    if args.command == "bank":
        result = qualify(args.path)
    elif args.command == "verify":
        result = verify(args.path)
    else:
        result = replay_check(args.path)
    print(json.dumps(result, sort_keys=True))
    if args.command == "bank" and not result["valid"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
