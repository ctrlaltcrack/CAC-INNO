import os
import tempfile

_TEMP_DB_DIR = tempfile.mkdtemp(prefix="cac_pytest_")
_TEMP_DB_PATH = os.path.join(_TEMP_DB_DIR, "test_cac_innovations.db").replace("\\", "/")
os.environ["DATABASE_URL"] = f"sqlite:///{_TEMP_DB_PATH}"


def pytest_configure(config):
    from app.database.init_db import init_database
    init_database()


def pytest_unconfigure(config):
    from app.database.session import engine
    engine.dispose()
    for suffix in ("", "-journal", "-wal", "-shm"):
        path = _TEMP_DB_PATH + suffix
        if os.path.exists(path):
            try:
                os.remove(path)
            except OSError:
                pass
    try:
        os.rmdir(_TEMP_DB_DIR)
    except OSError:
        pass
