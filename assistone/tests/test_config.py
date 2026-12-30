import unittest

from cryptography.fernet import Fernet
from pydantic import ValidationError

from app.config import DEFAULT_OAUTH_SCOPES, DEFAULT_SIGNING_KEY
from tests.helpers import make_settings


class ConfigTests(unittest.TestCase):
    def test_local_defaults_are_valid(self) -> None:
        settings = make_settings()
        self.assertEqual(settings.environment, "local")
        self.assertEqual(settings.oauth_scopes, DEFAULT_OAUTH_SCOPES)
        self.assertEqual(settings.retention_days, 365)

    def test_forbidden_scopes_are_rejected(self) -> None:
        for scope in ("Calendars.ReadWrite", "Mail.Send"):
            with self.subTest(scope=scope), self.assertRaises(ValidationError):
                make_settings(oauth_scopes=[*DEFAULT_OAUTH_SCOPES, scope])

    def test_non_local_rejects_default_signing_key(self) -> None:
        with self.assertRaises(ValidationError):
            make_settings(
                environment="staging",
                database_url="postgresql+psycopg2://user:secret@localhost:5432/assistone",
                service_signing_key=DEFAULT_SIGNING_KEY,
            )

    def test_non_local_rejects_sqlite_and_weak_db_password(self) -> None:
        strong_key = "k" * 48
        with self.assertRaises(ValidationError):
            make_settings(
                environment="staging",
                database_url="sqlite+pysqlite:///./test.db",
                service_signing_key=strong_key,
            )
        with self.assertRaises(ValidationError):
            make_settings(
                environment="production",
                database_url="postgresql+psycopg2://crm_app:StrongPassword123@localhost:5432/assistone",
                service_signing_key=strong_key,
            )

    def test_non_local_accepts_hardened_configuration(self) -> None:
        settings = make_settings(
            environment="production",
            database_url="postgresql+psycopg2://assistone:random-secret@localhost:5432/assistone",
            service_signing_key="s" * 48,
            token_encryption_key=Fernet.generate_key().decode("ascii"),
        )
        self.assertEqual(settings.environment, "production")

    def test_invalid_log_level_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            make_settings(log_level="VERBOSE")


if __name__ == "__main__":
    unittest.main()
