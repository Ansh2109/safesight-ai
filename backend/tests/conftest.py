import os
import tempfile
from pathlib import Path

import pytest

case = tempfile.TemporaryDirectory()
os.environ["SS_HOME"] = str(Path(case.name) / "test")


@pytest.fixture(autouse=True)
def independent_ledger():
    from app.auth import attempts
    from app.database import HOME, engine

    attempts.clear()
    engine.dispose()
    assert HOME.parent == Path(case.name)
    for file in HOME.glob("safesight.sqlite*"):
        file.unlink()


def pytest_sessionfinish(session, exitstatus):
    from app.database import engine

    engine.dispose()
    case.cleanup()
