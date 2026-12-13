import pytest

from backend import config
from backend.pipeline import run as pipeline


@pytest.fixture(scope="session")
def api_client(tmp_path_factory):
    """Build a small real database (first 5,000 sample rows) and point the app at it."""
    tmp = tmp_path_factory.mktemp("db")
    sample = tmp / "sample.csv"
    with open(config.DEFAULT_INPUT, encoding="utf-8-sig") as src, open(sample, "w") as out:
        for i, line in enumerate(src):
            if i > 5000:
                break
            out.write(line)
    mp = pytest.MonkeyPatch()
    mp.setattr(config, "PROCESSED_DIR", tmp)
    mp.setattr(config, "EXCLUDED_LOG", tmp / "excluded.csv")
    mp.setattr(config, "CLEANING_REPORT", tmp / "report.json")
    db_path = tmp / "test.db"
    pipeline.run(sample, db_path)

    from backend import app as app_module
    mp.setattr(config, "DB_PATH", db_path)
    app_module._local.con = None
    app_module._cache.clear()
    yield app_module.app.test_client()
    mp.undo()
    app_module._local.con = None
