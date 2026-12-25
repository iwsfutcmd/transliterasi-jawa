"""Verify the identities of public corpora and optional local held-out samples."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "data/eval/benchmarks.json"


def fingerprint(path: Path) -> dict:
    """Match LF and CRLF checkouts while detecting reordering and whitespace edits."""
    data = path.read_bytes().replace(b"\r\n", b"\n")
    return {"sha256": hashlib.sha256(data).hexdigest(),
            "records": sum(bool(line.strip()) for line in data.decode("utf-8").splitlines())}


def verify(path: Path, expected: dict) -> None:
    actual = fingerprint(path)
    if actual != expected:
        raise ValueError(f"{path.name} differs from the recorded sample. "
                         f"Expected {expected}, got {actual}")


def load_manifest() -> dict:
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def identify_held(path: Path) -> dict:
    actual = fingerprint(path)
    samples = load_manifest()["samples"]
    name = next((k for k, data in samples.items() if data["held"] == actual), "unregistered")
    return {"sample": name, **actual}


def main() -> None:
    manifest = load_manifest()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sample", choices=manifest["samples"])
    parser.add_argument("--held", type=Path)
    parser.add_argument("--training", type=Path)
    args = parser.parse_args()
    if bool(args.sample) != bool(args.held):
        parser.error("supply --sample and --held together")
    if args.training and not args.sample:
        parser.error("--training also requires --sample and --held")
    try:
        for name, expected in manifest["public"].items():
            verify(MANIFEST.parent / name, expected)
            print(f"{name} verified ({expected['records']} records)")
        if args.sample:
            sample = manifest["samples"][args.sample]
            verify(args.held, sample["held"])
            print(f"{args.sample} held-out data verified")
            if args.training:
                verify(args.training, sample["training"])
                print(f"{args.sample} training data verified")
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
