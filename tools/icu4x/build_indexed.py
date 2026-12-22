"""Build a separate +indexed test wheel without editing Cargo's cached sources."""

import json
import shutil
import subprocess
import sys
import tarfile
from configparser import ConfigParser
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "dist" / "icu4x-indexed"


def main() -> None:
    metadata = json.loads(subprocess.check_output(
        ["cargo", "metadata", "--locked", "--format-version", "1"], cwd=HERE
    ))
    (icu,) = [p for p in metadata["packages"] if p["name"] == "icu_experimental"]
    if icu["version"] != "0.7.0":
        raise RuntimeError("Review rule-index.patch before changing the ICU4X version")

    with TemporaryDirectory() as tmp:
        # Start from the same source distribution as the stock wheel.
        build = [sys.executable, "-m", "build"]
        subprocess.run([*build, "--sdist", "--outdir", tmp], cwd=ROOT, check=True)
        (archive,) = Path(tmp).glob("*.tar.gz")
        with tarfile.open(archive) as sdist:
            sdist.extractall(tmp, filter="data")
        (project,) = [path for path in Path(tmp).iterdir() if path.is_dir()]
        binding = project / "tools" / "icu4x"
        source = binding / "icu_experimental"
        shutil.copytree(Path(icu["manifest_path"]).parent, source)
        subprocess.run(["git", "apply", HERE / "rule-index.patch"], cwd=source, check=True)
        with (binding / "Cargo.toml").open("a", encoding="utf-8") as manifest:
            manifest.write('\n[patch.crates-io]\nicu_experimental = { path = "icu_experimental" }\n')
        subprocess.run(["cargo", "update", "--offline", "-p", "icu_experimental"], cwd=binding, check=True)

        config = ConfigParser()
        config.read(project / "setup.cfg")
        config["egg_info"] = {"tag_build": "+indexed"}
        with (project / "setup.cfg").open("w", encoding="utf-8") as f:
            config.write(f)
        subprocess.run([*build, "--wheel", "--outdir", OUT], cwd=project, check=True)


if __name__ == "__main__":
    main()
