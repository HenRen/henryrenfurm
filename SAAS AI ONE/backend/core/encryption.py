# WBS 1A.8.2 — AES-256-GCM credential encryption
# Key stored in env var CREDENTIALS_ENCRYPTION_KEY (base64, 32 bytes)
import base64
import os
from typing import Dict

from cryptography.hazmat.primitives.ciphers.aead import AESGCM


class EncryptionError(Exception):
    pass


def _load_key() -> bytes:
    """Load AES-256 key from environment variable (32 raw bytes, base64-encoded)."""
    raw = os.environ.get("CREDENTIALS_ENCRYPTION_KEY", "")
    if not raw:
        raise EncryptionError(
            "CREDENTIALS_ENCRYPTION_KEY is not set. "
            "Generate with: python -c \"import os,base64; print(base64.b64encode(os.urandom(32)).decode())\""
        )
    try:
        key = base64.b64decode(raw)
    except Exception as exc:
        raise EncryptionError(f"CREDENTIALS_ENCRYPTION_KEY is not valid base64: {exc}") from exc
    if len(key) != 32:
        raise EncryptionError(
            f"CREDENTIALS_ENCRYPTION_KEY must decode to exactly 32 bytes (got {len(key)})"
        )
    return key


def encrypt_credentials(credentials: Dict[str, str]) -> bytes:
    """Serialize and AES-256-GCM encrypt a credentials dict.

    Returns base64(nonce[12] + ciphertext + tag[16]).
    The nonce is randomly generated per call — two encryptions of the same
    plaintext produce different ciphertexts (nonce reuse is prevented).
    """
    import json

    key = _load_key()
    plaintext = json.dumps(credentials, ensure_ascii=False).encode("utf-8")
    nonce = os.urandom(12)
    aesgcm = AESGCM(key)
    ciphertext_with_tag = aesgcm.encrypt(nonce, plaintext, None)
    return base64.b64encode(nonce + ciphertext_with_tag)


def decrypt_credentials(encrypted: bytes) -> Dict[str, str]:
    """Decrypt and deserialize credentials encrypted by encrypt_credentials."""
    import json

    key = _load_key()
    try:
        raw = base64.b64decode(encrypted)
        nonce = raw[:12]
        ciphertext_with_tag = raw[12:]
        aesgcm = AESGCM(key)
        plaintext = aesgcm.decrypt(nonce, ciphertext_with_tag, None)
        return json.loads(plaintext.decode("utf-8"))
    except Exception as exc:
        raise EncryptionError(f"Credentials decryptie mislukt: {exc}") from exc
