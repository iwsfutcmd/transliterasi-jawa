"""Aksara Jawa to Latin (PUJL), with word spaces.

    python -m transliterasi_jawa [--traditional] [--latin] [--no-segment] [TEXT …]

Reads TEXT, or standard input line by line. --traditional reads Traditional spelling (KAJ 2021);
--latin takes text already in PUJL and only adds spaces; --no-segment gives the transform's output
alone.
"""

from __future__ import annotations

import argparse
import sys

from transliterasi_jawa.segment import segment
from transliterasi_jawa.transforms import to_latin


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("text", nargs="*")
    ap.add_argument("--traditional", action="store_true", help="read Traditional spelling")
    ap.add_argument("--latin", action="store_true", help="input is PUJL already: only segment it")
    ap.add_argument("--no-segment", action="store_true", help="the transform alone")
    args = ap.parse_args()
    lines = [" ".join(args.text)] if args.text else (l.rstrip("\n") for l in sys.stdin)
    for line in lines:
        out = line if args.latin else to_latin(line, args.traditional)
        print(out if args.no_segment else segment(out))


if __name__ == "__main__":
    main()
