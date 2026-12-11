"""The Javanese transforms of cldr-rbt, compiled with PyICU.

They are read from the cldr-rbt checkout in `vendor/cldr-rbt` (a git submodule), or from the one
the environment variable CLDR_RBT names.
"""

from __future__ import annotations

import os
from functools import cache
from pathlib import Path

import icu

ROOT = Path(os.environ.get("CLDR_RBT") or Path(__file__).resolve().parents[2] / "vendor" / "cldr-rbt")

TO_AKSARA = "jv-Java-t-jv-latn"                 # PUJL → aksara, Simplified
TO_JGST = "jv-Latn-t-jv-latn-m0-jgst"           # PUJL → JGST, Traditional spelling
JGST_TO_AKSARA = "jv-Java-t-jv-latn-m0-jgst"    # JGST → aksara
SIMPLIFIED = "jv-Latn-t-jv-java"                # Simplified aksara → PUJL
TRADITIONAL = "jv-Latn-t-jv-java-m0-trad"       # Traditional aksara → PUJL


@cache
def transform(transform_id: str) -> icu.Transliterator:
    xml = (ROOT / "common" / "transforms" / f"{transform_id}.xml").read_text()
    rules = xml[xml.index("<![CDATA[") + 9 : xml.index("]]>")]
    return icu.Transliterator.createFromRules(transform_id, rules, icu.UTransDirection.FORWARD)


def run(transform_id: str, text: str) -> str:
    return transform(transform_id).transliterate(text)


def to_aksara(pujl: str, traditional: bool = False) -> str:
    """Javanese in PUJL to aksara Jawa, in Simplified or Traditional spelling."""
    if traditional:
        return run(JGST_TO_AKSARA, run(TO_JGST, pujl))
    return run(TO_AKSARA, pujl)


# Line-break opportunities some writers and tools put between aksara, inside words as well as
# between them (ꦠꦁ\u200bꦒꦭ꧀ tanggal): not letters, and not word spaces.
BREAKS = dict.fromkeys(map(ord, "\u200b\u2060"))


def without_breaks(aksara: str) -> str:
    return aksara.translate(BREAKS)


def to_latin(aksara: str, traditional: bool = False) -> str:
    """Aksara Jawa to PUJL, read as Simplified or Traditional spelling (no dictionary)."""
    return run(TRADITIONAL if traditional else SIMPLIFIED, without_breaks(aksara))
