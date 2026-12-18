"""Administration CLI, run with the owner DSN (TIP_OWNER_DSN). User management UI arrives later (FR-19).

python -m tip_api.admin org "Acme IT"
python -m tip_api.admin user "Acme IT" asha@acme.test "Asha" bid_desk,presales      # password read from TIP_NEW_PASSWORD
python -m tip_api.admin worker "Acme IT" darshan-laptop parse_document,extract_requirements   # prints the token once
python -m tip_api.admin ai "Acme IT" sarvam sarvam-105b < keyfile    # D-016: AI key from standard input, stored encrypted
"""
import os
import sys
from pathlib import Path

from sqlalchemy import create_engine, text

from .audit import record
from .routers.ai import PROVIDERS
from .secretbox import SecretBox, hint
from .security import hash_password, new_token, token_hash


def main(argv):
    eng = create_engine(os.environ["TIP_OWNER_DSN"])
    cmd, org = argv[0], argv[1]
    with eng.begin() as c:
        if cmd == "org":
            c.execute(text("INSERT INTO organization (name) VALUES (:n) ON CONFLICT (name) DO NOTHING"), {"n": org})
            print("organization ready")
            return
        oid = c.execute(text("SELECT id FROM organization WHERE name = :n"), {"n": org}).scalar_one()
        if cmd == "user":
            email, name, roles = argv[2], argv[3], argv[4].split(",")
            pw = os.environ["TIP_NEW_PASSWORD"]
            uid = c.execute(text("""INSERT INTO app_user (organization_id, email, display_name, password_hash) VALUES (:o, :e, :n, :h)
                                    RETURNING id"""), {"o": oid, "e": email, "n": name, "h": hash_password(pw)}).scalar_one()
            for r in roles:
                c.execute(text("INSERT INTO user_role VALUES (:u, :r)"), {"u": uid, "r": r})
            print(f"user {uid}")
        elif cmd == "worker":
            tok = new_token()
            c.execute(text("""INSERT INTO worker (organization_id, name, token_hash, capabilities) VALUES (:o, :n, :h, :c)
                              ON CONFLICT (name) DO UPDATE SET token_hash = EXCLUDED.token_hash, capabilities = EXCLUDED.capabilities"""),
                      {"o": oid, "n": argv[2], "h": token_hash(tok), "c": argv[3].split(",")})
            print(tok)
        elif cmd == "ai":
            provider, model = argv[2], argv[3]
            if provider not in PROVIDERS:
                sys.exit(f"provider must be one of {', '.join(PROVIDERS)}")
            key = sys.stdin.read().strip() if PROVIDERS[provider]["needs_key"] else ""
            if PROVIDERS[provider]["needs_key"] and not key:
                sys.exit("no key on standard input")
            box = SecretBox(os.environ.get("TIP_SECRET_KEY") or None, Path(os.environ.get("TIP_STORAGE_DIR", "/data/files")))
            c.execute(text("""INSERT INTO ai_setting (organization_id, provider, base_url, model, api_key_enc, key_hint)
                              VALUES (:o, :p, :b, :m, :k, :h)
                              ON CONFLICT (organization_id) DO UPDATE SET provider = :p, base_url = :b, model = :m, api_key_enc = :k,
                              key_hint = :h, updated_at = now(), updated_by = NULL, row_version = ai_setting.row_version + 1"""),
                      {"o": oid, "p": provider, "b": PROVIDERS[provider]["base_url"] or None, "m": model,
                       "k": box.seal(key) if key else None, "h": hint(key) if key else None})
            record(c, str(oid), ("system", "admin-cli"), "ai.settings_change", "organization", str(oid),
                   after={"provider": provider, "model": model, "key_changed": bool(key)})
            print(f"AI provider set: {provider} {model}" + (f", key ending {hint(key)}" if key else ""))


if __name__ == "__main__":
    main(sys.argv[1:])
