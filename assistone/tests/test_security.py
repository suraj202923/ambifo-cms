import time
import unittest

from cryptography.fernet import Fernet

from app.errors import AssistOneError
from app.security.service_auth import sign_service_jwt, verify_service_jwt
from app.security.tokens import decrypt_secret, encrypt_secret

from .helpers import make_settings


class SecurityTests(unittest.TestCase):
    def test_token_encryption_roundtrip_and_wrong_key(self) -> None:
        settings = make_settings(token_encryption_key=Fernet.generate_key().decode("ascii"))
        ciphertext = encrypt_secret("access-secret-value", settings)
        self.assertNotIn("access-secret-value", ciphertext)
        self.assertEqual(decrypt_secret(ciphertext, settings), "access-secret-value")

        other = make_settings(token_encryption_key=Fernet.generate_key().decode("ascii"))
        with self.assertRaises(AssistOneError) as ctx:
            decrypt_secret(ciphertext, other)
        self.assertEqual(ctx.exception.code, "TOKEN_DECRYPTION_FAILED")

    def test_service_jwt_verification(self) -> None:
        settings = make_settings()
        key = settings.service_signing_key.get_secret_value()
        token = sign_service_jwt(
            {"crm_user_id": 7, "email": "User@Ambifo.com", "is_admin": True},
            key,
        )
        principal = verify_service_jwt(token, settings)
        self.assertEqual(principal.crm_user_id, 7)
        self.assertEqual(principal.email, "user@ambifo.com")
        self.assertTrue(principal.is_admin)

        expired = sign_service_jwt(
            {"crm_user_id": 7, "email": "user@ambifo.com", "is_admin": False, "exp": int(time.time()) - 120},
            key,
        )
        with self.assertRaises(AssistOneError) as ctx:
            verify_service_jwt(expired, settings)
        self.assertEqual(ctx.exception.code, "UNAUTHORIZED")

        with self.assertRaises(AssistOneError) as ctx:
            verify_service_jwt(token, make_settings(service_signing_key="z" * 48))
        self.assertEqual(ctx.exception.code, "UNAUTHORIZED")

    def test_non_local_requires_token_encryption_key(self) -> None:
        from pydantic import ValidationError

        with self.assertRaises(ValidationError):
            make_settings(
                environment="staging",
                database_url="postgresql+psycopg2://assistone:random@localhost:5432/assistone",
                service_signing_key="s" * 48,
            )


if __name__ == "__main__":
    unittest.main()
