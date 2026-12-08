#!/usr/bin/env python3
"""Print Python version, CUDA/GPU availability, package versions, and HF gated access status."""

from __future__ import annotations

import argparse
import json

from ch2tr.utils.env import check_environment


def main() -> None:
    parser = argparse.ArgumentParser(description="Check CH2TR runtime environment.")
    parser.add_argument("--check-gated-hf", action="store_true", help="Attempt live check of gated FLORES+ access")
    args = parser.parse_args()

    info = check_environment(check_gated_hf=args.check_gated_hf)
    print(json.dumps(info, indent=2))


if __name__ == "__main__":
    main()
