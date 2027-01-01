import argparse
import json
import shutil
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path


def table_counts(db_path: Path) -> dict[str, int]:
    with closing(sqlite3.connect(db_path)) as conn:
        tables = [
            row[0]
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")
        ]
        return {table: int(conn.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]) for table in sorted(tables)}


def run_sqlite_drill(db_path: Path) -> dict:
    if not db_path.is_file():
        raise FileNotFoundError(db_path)
    source_counts = table_counts(db_path)
    with tempfile.TemporaryDirectory() as tmp:
        backup = Path(tmp) / "backup.sqlite"
        restored = Path(tmp) / "restored.sqlite"
        with closing(sqlite3.connect(db_path)) as conn, closing(sqlite3.connect(backup)) as backup_conn:
            conn.backup(backup_conn)
        shutil.copyfile(backup, restored)
        with closing(sqlite3.connect(restored)) as conn:
            integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
        restored_counts = table_counts(restored)
    return {
        "integrity": integrity,
        "source_counts": source_counts,
        "restored_counts": restored_counts,
        "match": integrity == "ok" and source_counts == restored_counts,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="AssistOne local SQLite backup/restore drill")
    parser.add_argument("--db-url", default="sqlite+pysqlite:///./assistone_local.db")
    args = parser.parse_args()
    if not args.db_url.startswith("sqlite"):
        parser.error("Non-SQLite databases require the staging PostgreSQL restore drill")
    path = Path(args.db_url.split("///", 1)[-1])
    report = run_sqlite_drill(path)
    print(json.dumps(report, indent=2))
    return 0 if report["match"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
