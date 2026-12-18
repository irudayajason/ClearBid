#!/usr/bin/env bash
# P8 (D-015, NFR-12): restore a backup made by backup.sh into the running stack, replacing its data.
# Usage (repository root, Git Bash): deploy/scripts/restore.sh backups/<folder> --yes
# Checks the checksums first. Extensions are not dropped or recreated (they are owned by the superuser); every other
# object is replaced. The hub should be stopped meanwhile: docker compose -f deploy/compose.yaml stop api
# Restore into a scratch stack first when in doubt (COMPOSE_PROJECT_NAME, TIP_DB_PORT, TIP_API_PORT; see docs/OPERATIONS.md).
set -euo pipefail
cd "$(dirname "$0")/../.."
IN="${1:?backup folder}"
[ "${2:-}" = "--yes" ] || { echo "This replaces the database and files of the running stack. Add --yes to go ahead."; exit 2; }
( cd "$IN" && sha256sum -c SHA256SUMS )
set -a; . "${TIP_ENV_FILE:-deploy/.env}"; set +a
C="docker compose -f deploy/compose.yaml --env-file ${TIP_ENV_FILE:-deploy/.env}"
$C stop api >/dev/null 2>&1 || true
# Objects are created as the migration role (D-015) when one is configured, so the hub can migrate them afterwards.
$C exec -T -e OWNER_ROLE="${TIP_MIGRATOR_USER:-}" db sh -c 'cat > /tmp/tip.dump && pg_restore -l /tmp/tip.dump | grep -v " EXTENSION " > /tmp/tip.list &&
  pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists --no-owner --role="${OWNER_ROLE:-$POSTGRES_USER}" -L /tmp/tip.list /tmp/tip.dump; rc=$?;
  rm -f /tmp/tip.dump /tmp/tip.list; exit $rc' < "$IN/tip.dump"
$C up -d api >/dev/null
$C exec -T api sh -c 'cd /data/files && tar xzf -' < "$IN/files.tgz"
echo "Restored from $IN"
