"""Print the Gemini models a key can actually call, and test one of them.

The Advanced settings page only offers models with a free quota. Google adds
and retires models between Mukai releases, so use this to check what your own
key really exposes before wiring a new one into the catalogue.

    python tools/list_gemini_models.py                 # list everything
    python tools/list_gemini_models.py --test 2.5-pro  # probe one model
"""

from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.env_config import first_env_value
from modules.utils.gemini_models import (
    GEMINI_MODELS,
    list_available_models,
    probe_model,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--key",
        default="",
        help="API key (defaults to GEMINI_API_KEY or GOOGLE_API_KEY)",
    )
    parser.add_argument(
        "--test",
        default="",
        metavar="MODEL_ID",
        help="send one real request to this model id, e.g. gemini-2.5-pro",
    )
    args = parser.parse_args()

    key = args.key or first_env_value("GEMINI_API_KEY", "GOOGLE_API_KEY")
    if not key:
        print("No API key. Pass --key or set GEMINI_API_KEY.")
        return 1

    if args.test:
        try:
            probe_model(key, args.test)
        except Exception as exc:
            print(f"{args.test}: FAILED - {exc}")
            return 1
        print(f"{args.test}: OK")
        return 0

    try:
        available = list_available_models(key)
    except Exception as exc:
        print(f"Could not list models: {exc}")
        return 1

    offered = {api_id for _, api_id in GEMINI_MODELS}
    print(f"{len(available)} Gemini models answer to this key:\n")
    for name in sorted(available):
        mark = "in Mukai" if name in offered else ""
        print(f"  {name:<40} {mark}")

    missing = sorted(offered - set(available))
    if missing:
        print("\nOffered by Mukai but not available to this key:")
        for name in missing:
            print(f"  {name}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
