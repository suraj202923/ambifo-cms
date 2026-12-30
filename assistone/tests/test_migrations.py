import os
import tempfile
import unittest
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect

from app import models  # noqa: F401
from app.config import get_settings
from app.database import Base

ROOT = Path(__file__).resolve().parent.parent
EXPECTED_TABLES = set(Base.metadata.tables) | {"alembic_version"}


class MigrationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        db_path = (Path(self.tmpdir.name) / "migration.db").as_posix()
        self.db_url = f"sqlite+pysqlite:///{db_path}"
        self.previous_env = os.environ.get("ASSISTONE_DATABASE_URL")
        os.environ["ASSISTONE_DATABASE_URL"] = self.db_url
        get_settings.cache_clear()
        self.config = Config(str(ROOT / "alembic.ini"))
        self.config.set_main_option("script_location", str(ROOT / "migrations"))

    def tearDown(self) -> None:
        if self.previous_env is None:
            os.environ.pop("ASSISTONE_DATABASE_URL", None)
        else:
            os.environ["ASSISTONE_DATABASE_URL"] = self.previous_env
        get_settings.cache_clear()
        self.tmpdir.cleanup()

    def test_upgrade_and_downgrade(self) -> None:
        command.upgrade(self.config, "head")
        engine = create_engine(self.db_url)
        try:
            self.assertEqual(set(inspect(engine).get_table_names()), EXPECTED_TABLES)
        finally:
            engine.dispose()

        command.downgrade(self.config, "base")
        engine = create_engine(self.db_url)
        try:
            self.assertEqual(set(inspect(engine).get_table_names()), {"alembic_version"})
        finally:
            engine.dispose()


if __name__ == "__main__":
    unittest.main()
