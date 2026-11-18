"""Refresh Windows CPU Core locks from a reviewed pip-download wheelhouse.

No installation, model loading, network calls or build execution. Upstream hash
verification/advisory review is a separate required release check.
"""

import argparse
from email.parser import BytesParser
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wheelhouse", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    expected = {"pip", "psutil", "pytest", "colorama", "iniconfig", "packaging", "pluggy", "pygments"}
    packages = {}
    for wheel in sorted(args.wheelhouse.glob("*.whl")):
        with ZipFile(wheel) as archive:
            members = archive.namelist()
            metadata = [n for n in members if n.endswith(".dist-info/METADATA")]
            if len(metadata) != 1:
                raise ValueError("Expected one distribution metadata file")
            info = BytesParser().parsebytes(archive.read(metadata[0]))
            name = info["Name"].lower().replace("_", "-")
            if name not in expected or name in packages:
                raise ValueError("Unexpected or duplicate wheel: " + name)
            licenses = [n for n in members if "license" in n.lower() or "copying" in n.lower()]
            packages[name] = {
                "name": name, "version": info["Version"], "filename": wheel.name,
                "sha256": sha256(wheel.read_bytes()).hexdigest(),
                "requires_python": info.get("Requires-Python"),
                "requires_dist": info.get_all("Requires-Dist", []),
                "license": info.get("License-Expression") or info.get("License"),
                "license_classifiers": [v for v in info.get_all("Classifier", []) if v.startswith("License ::")],
                "license_files": {n: sha256(archive.read(n)).hexdigest() for n in licenses},
                "model_weight_members": [n for n in members if Path(n).suffix.lower() in
                                         {".gguf", ".safetensors", ".onnx", ".h5", ".pt", ".npz"}],
            }
    if set(packages) != expected:
        raise ValueError("Incomplete reviewed wheel set: " + str(expected - packages.keys()))
    groups = {"bootstrap": {"pip"}, "brain-core": {"psutil"}, "brain-dev": expected - {"pip"}}
    args.output.mkdir(parents=True, exist_ok=True)
    for group, names in groups.items():
        lines = ["# Target: CPython3.14.4, Windows AMD64; reviewed wheel artifacts only.",
                 "# Regenerate using scripts/lock_brain_dependencies.py; see requirements/README.md."]
        for name in sorted(names):
            item = packages[name]
            lines += ["# " + item["filename"],
                      f"{name}=={item['version']} --hash=sha256:{item['sha256']}"]
        (args.output / (group + "-win-amd64-py314.lock")).write_text("\n".join(lines) + "\n", encoding="utf-8")
    (args.output / "artifacts-win-amd64-py314.json").write_text(
        json.dumps({"schema_version": 1, "target": "CPython3.14.4 Windows AMD64",
                    "packages": list(packages.values())}, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
