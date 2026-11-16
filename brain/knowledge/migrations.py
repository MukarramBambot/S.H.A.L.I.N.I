"""Non-destructive migration of the versioned Brain V1 TOON artifact."""

import os
from pathlib import Path
from tempfile import NamedTemporaryFile


DATA_DIR = Path(__file__).resolve().parents[1] / "data"


def _validate(payload):
    text = payload.decode("utf-8")
    markers = ("[version|spec|status]", "|1.0|TOON-V1|ACTIVE|", "project:", "subsystems:")
    if any(text.splitlines().count(marker) != 1 for marker in (markers[0], *markers[2:])):
        raise ValueError("Unrecognized legacy Brain TOON structure.")
    if sum(line.strip() == markers[1] for line in text.splitlines()) != 1:
        raise ValueError("Unsupported Brain TOON version.")
    return payload


def _publish_copy(path, payload):
    with NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        temporary = Path(handle.name)
        try:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
            handle.close()
            try:
                os.link(temporary, path)
            except FileExistsError:
                if path.read_bytes() != payload:
                    raise ValueError(f"Existing TOON file differs: {path}")
        finally:
            handle.close()
            temporary.unlink(missing_ok=True)


def resolve_legacy_toon(data_dir=DATA_DIR):
    root = Path(data_dir)
    target = root / "toon" / "a.toon"
    selected = target if target.is_file() else root / "a.toon"
    _validate(selected.read_bytes())
    return selected


def migrate_legacy_toon(data_dir=DATA_DIR):
    root = Path(data_dir)
    original = root / "a.toon"
    payload = _validate(original.read_bytes())
    target = root / "toon" / "a.toon"
    target.parent.mkdir(exist_ok=True)
    _publish_copy(target.with_suffix(".toon.bak"), payload)
    _publish_copy(target, payload)
    return resolve_legacy_toon(root)
