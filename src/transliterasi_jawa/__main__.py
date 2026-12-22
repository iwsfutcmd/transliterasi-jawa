"""Javanese between aksara and Latin.

    python -m transliterasi_jawa [--traditional] [--latin] [--no-segment] [--jgst] [TEXT …]
    python -m transliterasi_jawa --to-aksara [--traditional] [--no-normalize] [TEXT …]
    python -m transliterasi_jawa --normalize [TEXT …]

Reads TEXT, or standard input line by line. By default, aksara to Latin (PUJL) with word spaces:
--traditional reads Traditional spelling (KAJ 2021); --latin takes text already in PUJL and only
adds spaces; --no-segment gives the transform's output alone; --jgst gives JGST, letter for
letter, with the same word spaces. --to-aksara goes the other way,
from Latin in any spelling (normalized first, unless --no-normalize, and given the murda,
mahaprana and swara that aksara texts use), into Simplified aksara, or Traditional with
--traditional; each line is a paragraph, and starts with pada adeg-adeg ꧋ (KAJ p. 29), unless
--no-adeg. --normalize gives the standard PUJL alone.
"""

from __future__ import annotations

import argparse
import os
import sys

from transliterasi_jawa import Transliterator, normalize, segment


def main() -> None:
    # Redirected streams can default to a legacy code page on Windows.
    if not os.environ.get("PYTHONIOENCODING"):
        for stream in (sys.stdin, sys.stdout):
            if hasattr(stream, "reconfigure") and not stream.isatty():
                stream.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(
        prog="transliterasi-jawa",
        description="Read aksara Jawa as Latin with word spaces, or convert Latin with --to-aksara.",
    )
    ap.add_argument("text", nargs="*", help="text to convert (default: read UTF-8 lines from stdin)")
    ap.add_argument("--traditional", action="store_true", help="Traditional spelling")
    ap.add_argument("--latin", action="store_true", help="input is PUJL already: only segment it")
    ap.add_argument("--no-segment", action="store_true", help="the transform alone")
    ap.add_argument("--jgst", action="store_true", help="JGST, letter for letter, not PUJL")
    ap.add_argument("--to-aksara", action="store_true", help="Latin to aksara")
    ap.add_argument("--no-normalize", action="store_true", help="with --to-aksara: input is PUJL")
    ap.add_argument("--no-adeg", action="store_true",
                    help="with --to-aksara: no pada adeg-adeg (꧋) starting each line")
    ap.add_argument("--normalize", action="store_true", help="Latin to standard PUJL only")
    args = ap.parse_args()
    engine = Transliterator(
        orthography="traditional" if args.traditional else "simplified",
        normalize=not args.no_normalize,
        segment=not args.no_segment,
    )
    lines = [" ".join(args.text)] if args.text else (l.rstrip("\n") for l in sys.stdin)
    for line in lines:
        if args.normalize:
            print(normalize(line))
        elif args.to_aksara:
            print(engine.to_aksara(line, paragraphs=not args.no_adeg))
        elif args.jgst:
            print(engine.to_jgst(line))
        elif args.latin:
            print(line if args.no_segment else segment(line, traditional=args.traditional))
        else:
            print(engine.to_latin(line))


if __name__ == "__main__":
    main()
