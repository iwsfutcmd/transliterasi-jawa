"""Time each backend in a separate process. Matching digests mean matching output."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from statistics import median
from timeit import repeat

from transliterasi_jawa import latin_to_aksara, to_aksara, to_latin, transliterate, transliterate_jgst
from transliterasi_jawa.transforms import ICU4X


def measure(fn, lines: list[str], traditional: bool) -> list[str]:
    # Warm up compilation, dictionary loading and caches before timing.
    output = [fn(line, traditional) for line in lines]
    digest = hashlib.sha256(json.dumps(output).encode()).hexdigest()[:16]

    def run():
        for line in lines:
            fn(line, traditional)

    seconds = median(repeat(run, number=1, repeat=3))
    print(f"{fn.__name__:20} {seconds:8.3f}s  {digest}", flush=True)
    return output


def main() -> None:
    corpus = Path(__file__).resolve().parents[2] / "data" / "eval" / "wikipedia.txt"
    lines = corpus.read_text(encoding="utf-8").splitlines()
    print("ICU4X" if ICU4X else "PyICU", len(lines), "sentences")
    for traditional in (False, True):
        print("Traditional" if traditional else "Simplified")
        measure(to_aksara, lines, traditional)
        aksara = measure(latin_to_aksara, lines, traditional)
        for reader in (to_latin, transliterate, transliterate_jgst):
            measure(reader, aksara, traditional)


if __name__ == "__main__":
    main()
