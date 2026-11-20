"""Isolate the newly governed legacy execution DB without weakening policies."""
from pathlib import Path
from tempfile import TemporaryDirectory
import pytest

@pytest.fixture(autouse=True)
def isolated_legacy_execution(monkeypatch):
    from brain import legacy_runtime
    from brain.knowledge.sqlite_store import BrainSQLiteStore
    from brain import worker_supervisor
    workers = worker_supervisor.ReadWorkerSupervisor()
    monkeypatch.setattr(worker_supervisor, 'supervisor', workers)
    with TemporaryDirectory(dir=Path.cwd()) as directory:
        instances=[]
        monkeypatch.setattr(legacy_runtime,'_boundary',None)
        monkeypatch.setattr(legacy_runtime,'_closing',False)
        def isolated():
            if not instances:
                instances.append(legacy_runtime.LegacyBoundary(BrainSQLiteStore(str(Path(directory)/'execution.db'))))
                monkeypatch.setattr(legacy_runtime,'_boundary',instances[0])
            return instances[0]
        monkeypatch.setattr(legacy_runtime,'boundary',isolated)
        yield
        for item in instances:
            assert item.shutdown(3).settled
        assert not workers.shutdown(3)
