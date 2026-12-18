#!/bin/sh
# P8 (D-015). Runs once, after 01-roles.sh, when the database volume is created.
# The hub runs migrations as tip_migrator, which owns the database and its schema but is not a superuser, so a
# compromised hub cannot run server programs. The bootstrap superuser (POSTGRES_USER, tip_owner) is kept for
# maintenance only; the hub never gets its password. The extensions the migrations need are installed here, in the
# database and in template1, because pgvector is not a trusted extension (test databases are copied from template1).
set -e
for db in template1 "$POSTGRES_DB"; do
  psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$db" <<EOSQL
CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE EXTENSION IF NOT EXISTS vector;
EOSQL
done
if [ -n "$TIP_MIGRATOR_PASSWORD" ]; then
  psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" -v pw="$TIP_MIGRATOR_PASSWORD" -v db="$POSTGRES_DB" <<'EOSQL'
CREATE ROLE tip_migrator LOGIN NOSUPERUSER CREATEDB NOCREATEROLE PASSWORD :'pw';
GRANT pg_signal_backend TO tip_migrator;
ALTER DATABASE :"db" OWNER TO tip_migrator;
ALTER SCHEMA public OWNER TO tip_migrator;
EOSQL
fi
