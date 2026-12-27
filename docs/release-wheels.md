# Build and verify release wheels

Run **Actions → Release wheels → Run workflow** for a candidate, or push a
version tag starting with `v` when releasing. Packaging PRs also exercise
the workflow. It creates GitHub Actions artifacts only. Publication remains
a separate decision after the [licence review](../ROADMAP.md#distribution-and-integrations).

The source job uses the pinned submodules (cldr-rbt and Katantra) and stock ICU4X to build
the dictionaries once. The five wheel jobs download that same source archive.
They target manylinux and macOS on x86-64 and ARM64, and Windows on x86-64.
Each job tests the CPython 3.10 stable ABI wheel on 3.10 and installs it
again offline on 3.13. The installed package must pass the shared examples,
read with no writable dictionary cache and run both CLI entry points without
PyICU.

Download and unzip the artifact for your platform. In a fresh virtual
environment, point pip at the directory containing the wheel.

```sh
python -m pip install --no-index --find-links ./wheelhouse transliterasi-jawa
transliterasi-jawa --normalize "dheweke lungo"
```

Expect `dhèwèké lunga`. See the [local build steps](../README.md#build-a-wheel-with-the-precompiled-aksara-dictionary)
to generate a source archive and a wheel on your own machine. Run
`python -I tools/check_wheel.py` with the fresh environment active to
repeat the installed-package checks.
