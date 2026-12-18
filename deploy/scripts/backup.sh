#!/usr/bin/env bash
# P8 (D-015, NFR-12): back up the database and the file store.
# Usage (repository root, Git Bash): deploy/scripts/backup.sh [target folder]   default: backups/<UTC time>
# The folder holds tip.dump (pg_dump custom format), files.tgz (the file store) and SHA256SUMS. It contains tender
# documents: keep it off git (backups/ is ignored) and copy it to protected storage.
set -euo pipefail
cd "$(dirname "$0")/../.."
OUT="${1:-backups/$(date -u +%Y%m%dT%H%M%SZ)}"
mkdir -p "$OUT"
C="docker compose -f deploy/compose.yaml --env-file ${TIP_ENV_FILE:-deploy/.env}"
$C exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > "$OUT/tip.dump"
$C exec -T api sh -c 'cd /data/files && tar czf - .' > "$OUT/files.tgz"
( cd "$OUT" && sha256sum tip.dump files.tgz > SHA256SUMS )
$C exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Atc "select current_setting('"'"'server_version'"'"'), (select version_num from alembic_version)"' > "$OUT/VERSION"
echo "Backup written to $OUT ($(du -sh "$OUT" | cut -f1))"
