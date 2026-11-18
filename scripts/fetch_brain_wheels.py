"""Fetch only reviewed Python wheels; verify SHA256 before publication."""

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import tempfile
from urllib.parse import urlparse
from urllib.request import urlopen


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--with-tests", action="store_true")
    args = parser.parse_args()
    repo = Path(__file__).resolve().parents[1]
    artifacts = json.loads((repo / "requirements/locks/artifacts-win-amd64-py314.json").read_text())
    audit = json.loads((repo / "docs/v4/PHASE_00_6_PACKAGE_AUDIT.json").read_text())
    sources = {p["name"]: p for p in audit["packages"]}
    args.destination.mkdir(parents=True, exist_ok=True)
    for item in artifacts["packages"]:
        if not args.with_tests and item["name"] not in {"pip", "psutil"}:
            continue
        source = sources[item["name"]]
        if source["sha256"] != item["sha256"]:
            raise ValueError("Artifact/audit digest mismatch")
        url = urlparse(source["artifact_url"])
        if url.scheme != "https" or url.hostname != "files.pythonhosted.org":
            raise ValueError("Unreviewed artifact host")
        filename = item["filename"]
        if Path(filename).name != filename or not filename.endswith(".whl"):
            raise ValueError("Unsafe artifact filename")
        target = args.destination / filename
        if target.exists():
            if target.is_symlink() or sha256(target.read_bytes()).hexdigest() != item["sha256"]:
                raise ValueError("Existing artifact differs; preserve and inspect it")
            print("Verified existing", filename)
            continue
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(dir=args.destination, delete=False) as handle:
                temporary = Path(handle.name)
                digest = sha256()
                with urlopen(source["artifact_url"], timeout=30) as response:
                    if urlparse(response.geturl()).hostname != "files.pythonhosted.org":
                        raise ValueError("Unreviewed redirect host")
                    while block := response.read(1024 * 1024):
                        digest.update(block)
                        handle.write(block)
            if digest.hexdigest() != item["sha256"]:
                raise ValueError("Downloaded artifact hash mismatch")
            # Link publication refuses collisions instead of overwriting another file.
            os.link(temporary, target)
            print("Verified download", filename)
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
