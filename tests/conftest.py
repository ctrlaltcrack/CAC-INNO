import os
import tempfile

_TEMP_DB_DIR = tempfile.mkdtemp(prefix="cac_pytest_")
_TEMP_DB_PATH = os.path.join(_TEMP_DB_DIR, "test_cac_innovations.db").replace("\\", "/")
os.environ["DATABASE_URL"] = f"sqlite:///{_TEMP_DB_PATH}"


def pytest_configure(config):
    import app.routers.projects as proj_router
    proj_router.PAYMENTS_DIR = os.path.join(_TEMP_DB_DIR, "payments")
    from app.database.init_db import init_database
    init_database()


def pytest_unconfigure(config):
    import shutil
    from app.database.session import engine
    engine.dispose()
    shutil.rmtree(_TEMP_DB_DIR, ignore_errors=True)
