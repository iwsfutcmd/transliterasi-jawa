"""On-demand identification of the selected backend and local language resources."""

from __future__ import annotations

import hashlib
import unicodedata
from collections.abc import Iterable
from pathlib import Path

from transliterasi_jawa.lexicon import DATA, WORDS
from transliterasi_jawa.transforms import ICU4X, TRANSFORMS


def _fingerprint(paths: Iterable[Path]) -> str | None:
    """Hash sorted file names and fixed-size content digests independently of checkout location."""
    digest = hashlib.sha256()
    files = sorted(paths, key=lambda p: p.name)
    if not files:
        return None
    for path in files:
        digest.update(path.name.encode("utf-8") + b"\0")
        digest.update(hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).digest())
    return digest.hexdigest()


def version_info() -> dict[str, str | None]:
    """Identify the distribution, backend, Python Unicode data, code, rules and linguistic data.

    This call imports the selected binding if available and reads the files on
    disk. It does not compile rules or build dictionaries. Missing distribution
    metadata, bindings or resource sets are reported as None.
    """
    from importlib.metadata import PackageNotFoundError, version

    try:
        package = version("transliterasi-jawa")
    except PackageNotFoundError:
        package = None

    engine = pyicu = None
    try:
        if ICU4X:
            from _jawa_icu4x import _native
            engine = getattr(_native, "ICU_EXPERIMENTAL_VERSION", None)
        else:
            import icu
            engine, pyicu = icu.ICU_VERSION, icu.VERSION
    except ImportError:
        # Source-only Latin usage does not require a native extension.
        pass

    return {
        "package_version": package,
        "backend": "ICU4X" if ICU4X else "PyICU",
        "engine_version": engine,
        "pyicu_version": pyicu,
        "python_unicode_version": unicodedata.unidata_version,
        "code_sha256": _fingerprint(Path(__file__).parent.glob("*.py")),
        "rules_sha256": _fingerprint(TRANSFORMS.glob("jv-*.xml")),
        "data_sha256": _fingerprint([*DATA.glob("*.tsv"), *WORDS.glob("*.tsv"), *WORDS.glob("rw.txt")]),
    }
