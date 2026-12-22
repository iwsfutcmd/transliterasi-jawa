"""Run the vendored Javanese examples and round trips with ICU4X."""

import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]


def main() -> int:
    os.environ.pop("TRANSLITERASI_JAWA_ICU4X", None)
    os.environ["CLDR_RBT"] = str(ROOT / "vendor" / "cldr-rbt")
    sys.path.insert(0, str(ROOT / "src"))
    sys.path.insert(0, str(ROOT / "vendor" / "cldr-rbt" / "tools"))
    import test_transforms as suite
    from _jawa_icu4x import Transliterator
    from transliterasi_jawa.transforms import TO_AKSARA, transform

    # Reuse one Python object across threads, then change rules under the same ID.
    writer = transform(TO_AKSARA)
    source = "Jawa"
    expected = writer.transliterate(source)
    with ThreadPoolExecutor(max_workers=1) as pool:
        assert pool.submit(writer.transliterate, source).result() == expected
    assert Transliterator(TO_AKSARA, "J > X;").transliterate(source) == "Xawa"
    assert writer.transliterate(source) == expected

    # Exercise candidate selection independently of the current CLDR rules.
    # The low byte of š is the same as that of a. Check both sides of the
    # 64-rule block boundaries, optional prefixes, cursor resets and sets.
    many = "".join(f"{chr(0x4E00 + i)} > y;" for i in range(130))
    edges = "".join(chr(0x4E00 + i) for i in (63, 64, 127, 128))
    for rules, text, result in (
        (many + "š > z; a > x;", "aš" + edges, "xzyyyy"),
        ("a? b > x; a > y; b > z;", "ab b a", "x x y"),
        ("a > |b; b > x; š > Z;", "aš", "xZ"),
        ("[a{bc}] > X; b > Y; c > Z;", "abc", "XX"),
        ("([ac]) } b > $1x; [abc]+ > y;", "abac", "axy"),
        ("$p = [ab]; $p+ > x; [[:L:]] > y;", "aabé", "xy"),
    ):
        assert Transliterator(TO_AKSARA, rules).transliterate(text) == result, rules

    ids = sorted(path.stem for path in suite.TRANSFORMS.glob("jv-*.xml"))
    if len(ids) != 7:
        raise RuntimeError("Expected seven transforms in the cldr-rbt submodule")
    # Keep the submodule's case selection, inverse chains and one-way exceptions.
    with patch.object(suite, "load", lambda path: transform(path.stem)):
        return suite.main(ids)


if __name__ == "__main__":
    sys.exit(main())
