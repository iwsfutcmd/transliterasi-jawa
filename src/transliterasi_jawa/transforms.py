"""The Javanese transforms of cldr-rbt, compiled with stock ICU4X by default.

They are bundled in wheels and read from the cldr-rbt submodule in a source checkout.
The environment variable CLDR_RBT overrides either location. Set TRANSLITERASI_JAWA_ICU4X=0
before importing the package to select the optional PyICU backend.
"""

from __future__ import annotations

import os
from functools import cache
from pathlib import Path
from typing import Protocol

ICU4X = os.environ.get("TRANSLITERASI_JAWA_ICU4X") != "0"

ROOT = Path(os.environ.get("CLDR_RBT") or Path(__file__).resolve().parents[2] / "vendor" / "cldr-rbt")
TRANSFORMS = Path(__file__).resolve().with_name("_rules")
if os.environ.get("CLDR_RBT") or not TRANSFORMS.is_dir():
    TRANSFORMS = ROOT / "common" / "transforms"

TO_AKSARA = "jv-Java-t-jv-latn"                 # PUJL → aksara, Simplified
TO_JGST = "jv-Latn-t-jv-latn-m0-jgst"           # PUJL → JGST, Traditional spelling
JGST_TO_AKSARA = "jv-Java-t-jv-latn-m0-jgst"    # JGST → aksara
SIMPLIFIED = "jv-Latn-t-jv-java"                # Simplified aksara → PUJL
TRADITIONAL = "jv-Latn-t-jv-java-m0-trad"       # Traditional aksara → PUJL


class _Transform(Protocol):
    def transliterate(self, text: str, /) -> str: ...


@cache
def transform(transform_id: str) -> _Transform:
    """Load the native engine only when an operation actually needs a transform."""
    try:
        if ICU4X:
            from _jawa_icu4x import Transliterator
        else:
            from icu import Transliterator, UTransDirection
    except ModuleNotFoundError as exc:
        if exc.name == "_jawa_icu4x":
            raise ImportError(
                "Missing the bundled ICU4X extension. Install a wheel or run "
                "`python -m pip install -e .` from the checkout with Rust installed."
            ) from exc
        if exc.name == "icu":
            raise ImportError(
                "TRANSLITERASI_JAWA_ICU4X=0 requires PyICU. Install PyICU or unset the variable."
            ) from exc
        raise
    xml = (TRANSFORMS / f"{transform_id}.xml").read_text(encoding="utf-8")
    rules = xml[xml.index("<![CDATA[") + 9 : xml.index("]]>")]
    if ICU4X:
        return Transliterator(transform_id, rules)
    return Transliterator.createFromRules(transform_id, rules, UTransDirection.FORWARD)


def run(transform_id: str, text: str) -> str:
    return transform(transform_id).transliterate(text)


def to_aksara(pujl: str, traditional: bool = False) -> str:
    """Javanese in PUJL to aksara Jawa, in Simplified or Traditional spelling."""
    if traditional:
        return run(JGST_TO_AKSARA, run(TO_JGST, pujl))
    return run(TO_AKSARA, pujl)


def to_latin(aksara: str, traditional: bool = False) -> str:
    """Aksara Jawa to PUJL, read as Simplified or Traditional spelling (no dictionary). A U+200B
    in the aksara is a word space, as the transforms read it."""
    return run(TRADITIONAL if traditional else SIMPLIFIED, aksara)
