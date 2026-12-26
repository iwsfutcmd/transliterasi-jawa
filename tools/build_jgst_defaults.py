"""Generate the JGST exceptions for Latin segmentation from katantra/words/jv/aksara.tsv.

Run from the checkout after updating the aksara counts or the PUJL to JGST
transform. The output follows the source word order and shares its CC BY-SA
4.0 licence and attribution (see README.md).
"""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from transliterasi_jawa import andhahan, annotate  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail if the checked-in table is stale")
    args = parser.parse_args()
    path = ROOT / "data" / "jgst_defaults.tsv"
    defaults = andhahan.build_defaults(annotate.spellings())
    text = andhahan.defaults_header() + "\n" + "".join(f"{k}\t{d}\n" for k, d in defaults.items())
    if args.check:
        if not path.is_file() or path.read_text(encoding="utf-8") != text:
            sys.exit("Stale JGST defaults. Run python tools/build_jgst_defaults.py")
    else:
        path.write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
