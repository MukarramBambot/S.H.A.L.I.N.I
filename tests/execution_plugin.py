"""Isolate the newly governed legacy execution DB without weakening policies."""
from pathlib import Path
from tempfile import TemporaryDirectory
import pytest

@pytest.fixture(autouse=True)
def isolated_legacy_execution():
    monkeypatch = pytest.MonkeyPatch()
    from brain import legacy_runtime
    from brain.knowledge.sqlite_store import BrainSQLiteStore
    from brain import worker_supervisor
    # Never detach a live production/global owner to isolate a test.
    assert not legacy_runtime._handoffs, 'active legacy handoffs before fixture'
    assert legacy_runtime._boundary is None, 'existing legacy boundary requires process isolation'
    assert not worker_supervisor.supervisor.owned, 'active read workers before fixture'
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
        try:
            yield
        finally:
            # Bootstrap tests can install a boundary through the original factory.
            current = legacy_runtime._boundary
            if current is not None and current not in instances:
                instances.append(current)
            reports = [item.shutdown(3) for item in instances]
            unsettled = workers.shutdown(3)
            assert all(report.settled for report in reports)
            assert not unsettled
            assert not legacy_runtime._handoffs
            # Failed cleanup deliberately leaves ownership reachable and blocks reuse.
            monkeypatch.undo()
