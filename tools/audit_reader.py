"""Compare the default aksara reader with the same search at zero boundary margin.

    python tools/audit_reader.py [data/eval/wikipedia.txt] [--show 10]

Count every input sentence with evaluate.py's aligned metric. A second pass
asks how many missed boundaries reappear when a competing path no longer
vetoes a cut. Whole-word shortcuts, candidate costs and final spelling
recovery still apply. The comparison changes no library settings.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from dataclasses import replace
from pathlib import Path

from evaluate import ROOT, aligned, skeleton, to_aksara, to_latin
from transliterasi_jawa.aksara_segment import SETTINGS, AksaraSegmenter


def score(sentence: str, raw: str, default: str, relaxed: str) -> Counter:
    gold, want = skeleton(sentence)
    result = Counter(sentences=1, boundaries=len(want))
    hits = []
    for name, text in (("default", default), ("relaxed", relaxed)):
        letters, cuts = skeleton(text)
        projected = cuts if gold == letters else aligned(gold, letters, cuts)
        found = want & projected
        hits.append(found)
        result[name + "_found"] = len(found)
        # Multiple cuts can project to the same position.
        result[name + "_false"] = len(cuts) - len(found)
        result[name + "_letters"] = int(letters == gold)
    result["recovered"] = len(hits[1] - hits[0])
    result["lost"] = len(hits[0] - hits[1])
    result["missed_by_both"] = len(want - hits[0] - hits[1])
    result["changed_correct_letters"] = int(skeleton(raw)[0] == gold and not result["default_letters"])
    return result


def audit(sentences: list[str], traditional: bool, show: int) -> dict:
    default = AksaraSegmenter(traditional)
    relaxed = AksaraSegmenter(traditional, replace(SETTINGS, margin=0))
    totals = {name: Counter() for name in ("all", "even", "odd")}
    examples = {"changed_correct_letters": [], "recovered": [], "missed_by_both": []}
    for n, sentence in enumerate(sentences, 1):
        aksara = to_aksara(sentence, traditional)
        raw = to_latin(aksara, traditional)
        reading, alternative = default(aksara), relaxed(aksara)
        row = score(sentence, raw, reading, alternative)
        totals["all"].update(row)
        totals["odd" if n % 2 else "even"].update(row)
        for key, items in examples.items():
            if row[key] and len(items) < show:
                items.append(dict(number=n, source=sentence, raw=raw,
                                  default=reading, relaxed=alternative))
    if show:
        totals["examples"] = examples
    return totals


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path, nargs="?", default=ROOT / "data/eval/wikipedia.txt")
    parser.add_argument("--show", type=int, default=0, help="include N sentences per error category")
    args = parser.parse_args()
    lines = [s for s in args.file.read_text(encoding="utf-8").splitlines() if s.strip()]
    print(json.dumps({system: audit(lines, system == "Traditional", args.show)
                      for system in ("Simplified", "Traditional")}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
