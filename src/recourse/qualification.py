"""Trusted CLI for deterministic local qualification."""
import argparse
import json
from pathlib import Path
from .bank import qualify
from .integrity import qualify_integrity
from .reward import score
from .provider_qualification import qualify_provider
from .study_qualification import qualify_study
from .trusted import replay_check, verify


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["verify", "replay-check", "bank", "integrity", "score", "provider", "study"])
    parser.add_argument("path", type=Path)
    args = parser.parse_args()
    if args.command == "bank":
        result = qualify(args.path)
    elif args.command == "study":
        result = qualify_study(args.path)
    elif args.command == "provider":
        result = qualify_provider(args.path)
    elif args.command == "integrity":
        result = qualify_integrity(args.path)
    elif args.command == "score":
        result = score(args.path)
    elif args.command == "verify":
        result = verify(args.path)
    else:
        result = replay_check(args.path)
    print(json.dumps(result, sort_keys=True))
    if args.command in {"bank", "integrity", "provider", "study"} and not result["valid"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
