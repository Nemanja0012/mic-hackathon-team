import os
import tempfile

import pytest

os.environ["SERVER_DATA_DIR"] = tempfile.mkdtemp(prefix="server-test-")
os.environ.setdefault("JOB_WORKERS", "2")


@pytest.fixture(scope="session")
def client():
    from fastapi.testclient import TestClient
    from app.main import app
    with TestClient(app) as c:
        yield c
