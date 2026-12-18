#!/usr/bin/env bash
# P8 (D-015): move an existing database to the non-superuser migration role, as deploy/db-init/02-harden.sh does for
# a new one. PostgreSQL never lets the bootstrap superuser (tip_owner) lose superuser rights, so instead:
#   1. pgcrypto and vector are installed in tip and template1 (pgvector is not trusted; test databases copy template1);
#   2. tip_migrator (NOSUPERUSER, CREATEDB) is created with TIP_MIGRATOR_PASSWORD from deploy/.env (generated there if
#      missing; never printed) and takes ownership of the database, the public schema and every table, sequence,
#      view and function in it (extension members excluded);
#   3. deploy/.env gets TIP_MIGRATOR_USER=tip_migrator, so the hub connects as it; the hub container is recreated.
# tip_owner stays a superuser for maintenance; the hub no longer has its password.
# Undo: as tip_owner, run the same ALTER ... OWNER TO tip_owner statements and remove TIP_MIGRATOR_USER from deploy/.env.
# Usage (repository root, Git Bash): deploy/scripts/harden-db.sh
set -euo pipefail
cd "$(dirname "$0")/../.."
ENV="${TIP_ENV_FILE:-deploy/.env}"
grep -q '^TIP_MIGRATOR_PASSWORD=' "$ENV" || printf 'TIP_MIGRATOR_PASSWORD=%s\n' "$(python -c 'import secrets; print(secrets.token_urlsafe(24))')" >> "$ENV"
set -a; . "$ENV"; set +a
C="docker compose -f deploy/compose.yaml --env-file $ENV"
for db in template1 tip; do
  $C exec -T db sh -c "psql -q -v ON_ERROR_STOP=1 -U \"\$POSTGRES_USER\" -d $db -c 'CREATE EXTENSION IF NOT EXISTS pgcrypto' -c 'CREATE EXTENSION IF NOT EXISTS vector'"
done
$C exec -T -e TIP_MIGRATOR_PASSWORD db sh -c 'psql -q -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v pw="$TIP_MIGRATOR_PASSWORD"' <<'EOSQL'
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'tip_migrator') THEN
    CREATE ROLE tip_migrator LOGIN NOSUPERUSER CREATEDB NOCREATEROLE;
  END IF;
END $$;
ALTER ROLE tip_migrator PASSWORD :'pw';
GRANT pg_signal_backend TO tip_migrator;
DO $$ DECLARE r record; BEGIN
  FOR r IN SELECT c.oid::regclass AS name, c.relkind FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
           WHERE n.nspname = 'public' AND c.relkind IN ('r', 'p', 'S', 'v', 'm')
             AND NOT EXISTS (SELECT 1 FROM pg_depend d WHERE d.objid = c.oid AND d.deptype = 'e')
             AND NOT (c.relkind = 'S' AND EXISTS (SELECT 1 FROM pg_depend d WHERE d.objid = c.oid AND d.deptype IN ('a', 'i')))
  LOOP
    EXECUTE format('ALTER %s %s OWNER TO tip_migrator',
                   CASE r.relkind WHEN 'S' THEN 'SEQUENCE' WHEN 'v' THEN 'VIEW' WHEN 'm' THEN 'MATERIALIZED VIEW' ELSE 'TABLE' END, r.name);
  END LOOP;
  FOR r IN SELECT p.oid::regprocedure AS name FROM pg_proc p JOIN pg_namespace n ON n.oid = p.pronamespace
           WHERE n.nspname = 'public' AND NOT EXISTS (SELECT 1 FROM pg_depend d WHERE d.objid = p.oid AND d.deptype = 'e')
  LOOP
    EXECUTE format('ALTER FUNCTION %s OWNER TO tip_migrator', r.name);
  END LOOP;
END $$;
ALTER SCHEMA public OWNER TO tip_migrator;
ALTER DATABASE tip OWNER TO tip_migrator;
EOSQL
grep -q '^TIP_MIGRATOR_USER=' "$ENV" || printf 'TIP_MIGRATOR_USER=tip_migrator\n' >> "$ENV"
$C up -d api >/dev/null
$C exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Atc "select tableowner, count(*) from pg_tables where schemaname = '"'"'public'"'"' group by 1"'
echo "Done. The hub now migrates and runs its owner tasks as tip_migrator (not a superuser)."
