"""Immutable file store: sha256/<aa>/<hash>. Write to temp, fsync, rename; identical content is stored once."""
import hashlib
import os
import tempfile
from pathlib import Path

from .errors import ApiError

ALLOWED = {
    b"%PDF-": "application/pdf",
    b"PK\x03\x04": "application/zip",   # DOCX and XLSX are zip containers; checked by extension below
}
OFFICE = {".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
          ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"}


def sniff(data: bytes, filename: str) -> str:
    for magic, mime in ALLOWED.items():
        if data.startswith(magic):
            if mime == "application/pdf":
                tail = data[-2048:]
                if b"%%EOF" not in tail:
                    raise ApiError(422, "E_CORRUPT", "The PDF appears truncated or corrupt")
                if b"/Encrypt" in data[-65536:] or b"/Encrypt" in data[:65536]:
                    raise ApiError(422, "E_ENCRYPTED", "Encrypted PDFs cannot be analysed; upload an unlocked copy")
                return mime
            ext = Path(filename).suffix.lower()
            if ext in OFFICE:
                return OFFICE[ext]
            raise ApiError(415, "E_UNSAFE_ARCHIVE", "Archives are not accepted in this release")
    raise ApiError(415, "E_UNSUPPORTED_TYPE", "Only PDF, DOCX and XLSX files are accepted")


class FileStore:
    def __init__(self, root: Path):
        self.root = root
        root.mkdir(parents=True, exist_ok=True)

    def put(self, data: bytes) -> tuple[str, str]:
        h = hashlib.sha256(data).hexdigest()
        key = f"sha256/{h[:2]}/{h}"
        dest = self.root / key
        if not dest.exists():
            dest.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=dest.parent)
            with os.fdopen(fd, "wb") as f:
                f.write(data)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, dest)
        return h, key

    def delete(self, key: str) -> bool:
        """D-013 retention: remove a stored file. Returns whether a file was removed."""
        p = self.path(key)
        if p.exists():
            p.unlink()
            return True
        return False

    def path(self, key: str) -> Path:
        p = (self.root / key).resolve()
        if self.root.resolve() not in p.parents:
            raise ApiError(400, "E_VALIDATION", "Bad storage key")
        return p
