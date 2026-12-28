import base64
import hashlib
import secrets

from cryptography.fernet import Fernet, InvalidToken

from app.config import settings


def generate_key() -> str:
    return Fernet.generate_key().decode()


def hash_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def get_cipher() -> Fernet:
    key = settings.ENCRYPTION_KEY.strip()

    if not key:
        raise RuntimeError("ENCRYPTION_KEY is not configured")

    try:
        return Fernet(key.encode())
    except Exception as exc:
        raise RuntimeError("Invalid ENCRYPTION_KEY") from exc


def encrypt_text(value: str) -> str:
    return get_cipher().encrypt(value.encode("utf-8")).decode()


def decrypt_text(value: str) -> str:
    try:
        return get_cipher().decrypt(value.encode()).decode("utf-8")
    except InvalidToken as exc:
        raise ValueError("Unable to decrypt this item") from exc


def generate_secret() -> str:
    return secrets.token_urlsafe(32)