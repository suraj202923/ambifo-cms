from app.config import Settings


def make_settings(**overrides: object) -> Settings:
    base: dict[str, object] = {
        "environment": "local",
        "database_url": "sqlite+pysqlite:///:memory:",
        "log_json": True,
    }
    base.update(overrides)
    return Settings(_env_file=None, **base)
