"""D-016: encryption for secrets people type into the portal (the AI provider key).

The key is TIP_SECRET_KEY (a Fernet key) when set. Otherwise one is made once in the storage folder (.secret_key,
mode 0600) so a prototype works without extra set-up; production deployments set TIP_SECRET_KEY in deploy/.env.
Stored values are never returned to the browser: the portal only sees whether a key is set and its last 4 characters.
"""
import os
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken


class SecretBox:
    def __init__(self, key: str | None, storage_dir: Path):
        self._key, self._dir = key, Path(storage_dir)
        self._f: Fernet | None = None

    def _fernet(self) -> Fernet:
        if self._f is None:
            key = self._key
            if not key:
                p = self._dir / ".secret_key"
                if not p.exists():
                    self._dir.mkdir(parents=True, exist_ok=True)
                    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                    with os.fdopen(fd, "w") as f:
                        f.write(Fernet.generate_key().decode())
                key = p.read_text().strip()
            self._f = Fernet(key.encode() if isinstance(key, str) else key)
        return self._f

    def seal(self, plain: str) -> str:
        return self._fernet().encrypt(plain.encode()).decode()

    def open(self, sealed: str | None) -> str | None:
        if not sealed:
            return None
        try:
            return self._fernet().decrypt(sealed.encode()).decode()
        except InvalidToken:          # the secret key changed: the stored key must be entered again
            return None


def hint(key: str) -> str:
    return "…" + key[-4:] if len(key) >= 8 else "…"
