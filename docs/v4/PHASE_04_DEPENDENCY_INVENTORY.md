# Phase04 dependency inventory

No packages installed or changed. Minimal Core reuses Phase00.6 locked Windows AMD64 CPython3.14.4 environment; pip check passed. Existing optional host TensorFlow2.22.0rc0/NumPy2.4.4 used only for real T1. Optional clean installation remains V4-003; no Linux/ARM64 verification. No new license/advisory clearance is claimed; unchanged lock/license audit remains authoritative for dependency scope.

SQLite standard library supports FTS5 on this host; indexed fallback tested. Dataclasses/contextvars/hashlib/threading/time/json suffice. APSW/Pydantic/Redis/embeddings/cloud frameworks rejected as unnecessary. Existing scheduler, Windows supervisor, tomllib config and installed telemetry reused. No training or weight download.

Actual minimal environment inventory:

```json
[{"name": "colorama", "version": "0.4.6"}, {"name": "iniconfig", "version": "2.3.1"}, {"name": "packaging", "version": "26.3"}, {"name": "pip", "version": "26.3"}, {"name": "pluggy", "version": "1.7.0"}, {"name": "psutil", "version": "7.2.2"}, {"name": "Pygments", "version": "2.21.0"}, {"name": "pytest", "version": "9.0.3"}]

```
