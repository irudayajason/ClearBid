#!/bin/sh
# Runs once when the database volume is created. The app role owns nothing and cannot bypass RLS.
set -e
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<EOSQL
CREATE ROLE tip_app LOGIN PASSWORD '${TIP_APP_PASSWORD}' NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE;
EOSQL
