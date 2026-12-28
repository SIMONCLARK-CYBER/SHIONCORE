
import hashlib
import secrets

def generate_key():
    return secrets.token_urlsafe(32)

def hash_text(value: str):
    return hashlib.sha256(value.encode()).hexdigest()

