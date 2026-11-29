import argparse
import json
from math import isfinite
from pathlib import Path
import sys

from .fixtures import FixtureCatalog
from .ollama import OPTIONS, OllamaModel
from .runtime import RunError, run
from .skills import SKILLS, load_skill


FIXTURES = {
    "site-config": "site-config.txt",
    "support-config": "support-config.txt",
}


def main() -> int:
    parser = argparse.ArgumentParser(description="Run a local fixture-only agent.")
    parser.add_argument("task")
    parser.add_argument("--fixture-root", type=Path, default=Path("fixtures"))
    parser.add_argument("--seconds", type=float, default=120)
    parser.add_argument("--require-fixture", action="append", default=[],
                        choices=tuple(FIXTURES))
    parser.add_argument("--discover", action="store_true", help="Offer fixture discovery.")
    parser.add_argument("--skill", choices=tuple(SKILLS))
    args = parser.parse_args()
    if not isfinite(args.seconds) or args.seconds <= 0:
        parser.error("--seconds must be finite and positive")

    catalog = FixtureCatalog(args.fixture_root, FIXTURES)

    def emit(record: dict) -> None:
        print(json.dumps(record), file=sys.stderr)

    try:
        model = OllamaModel()
        digest = model.verify_local_model(min(10, args.seconds))
        emit({"event": "configuration", "model_digest": digest, "options": OPTIONS})
        answer = run(
            model, args.task, catalog.read, emit, seconds=args.seconds,
            required_fixtures=frozenset(args.require_fixture),
            list_fixtures=catalog.list_ids if args.discover else None,
            skill=load_skill(args.skill) if args.skill else None,
        )
    except (RunError, ValueError) as error:
        print(f"Agent stopped: {error}", file=sys.stderr)
        return 1
    print(answer)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
