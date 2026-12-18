#!/usr/bin/env bash
# Clean-machine install (P8, D-015). Needs Docker Desktop running, Git Bash and Python on PATH.
# Creates deploy/.env with random secrets (never printed), starts the database and hub, creates the organisation and
# its first administrator, and issues the GPU worker's token into deploy/.env.
#
# Usage (repository root):
#   deploy/install.sh "<organisation name>" <admin email> "<admin name>"
# The administrator's password is read from TIP_NEW_PASSWORD if set, otherwise asked for (not echoed).
# Optional: COMPOSE_PROJECT_NAME, TIP_DB_PORT and TIP_API_PORT to run a second stack beside the first; TIP_ENV_FILE for
# another env file (default deploy/.env).
set -euo pipefail
cd "$(dirname "$0")/.."
ORG="${1:?organisation name}"; EMAIL="${2:?admin email}"; NAME="${3:?admin name}"
ENV="${TIP_ENV_FILE:-deploy/.env}"
rand() { python -c 'import secrets; print(secrets.token_urlsafe(24))'; }

docker info >/dev/null 2>&1 || { echo "Docker is not running. Start Docker Desktop and try again."; exit 1; }
if [ ! -f "$ENV" ]; then
  umask 077
  printf 'TIP_OWNER_PASSWORD=%s\nTIP_APP_PASSWORD=%s\nTIP_MIGRATOR_USER=tip_migrator\nTIP_MIGRATOR_PASSWORD=%s\nTIP_WORKER_TOKEN=\n' \
    "$(rand)" "$(rand)" "$(rand)" > "$ENV"
  echo "Created $ENV with new database passwords."
fi
set -a; . "$ENV"; set +a
C="docker compose -f deploy/compose.yaml --env-file $ENV"
$C up -d --build db api
for _ in $(seq 1 60); do
  curl -fsS "http://127.0.0.1:${TIP_API_PORT:-8000}/api/v1/health" >/dev/null 2>&1 && break
  sleep 2
done
curl -fsS "http://127.0.0.1:${TIP_API_PORT:-8000}/api/v1/health" >/dev/null || { echo "The hub did not start; see: $C logs api"; exit 1; }

if [ -z "${TIP_NEW_PASSWORD:-}" ]; then
  read -r -s -p "Password for $EMAIL (12 characters or more): " TIP_NEW_PASSWORD; echo
fi
[ ${#TIP_NEW_PASSWORD} -ge 12 ] || { echo "The password must have 12 characters or more."; exit 1; }
export TIP_NEW_PASSWORD
$C exec -T api python -m tip_api.admin org "$ORG" >/dev/null
$C exec -T -e TIP_NEW_PASSWORD api python -m tip_api.admin user "$ORG" "$EMAIL" "$NAME" admin,manager,bid_desk >/dev/null
if ! grep -q '^TIP_GPU_WORKER_TOKEN=' "$ENV"; then
  TOKEN=$($C exec -T api python -m tip_api.admin worker "$ORG" gpu-worker \
    parse_document,extract_requirements,reconcile_requirements,map_compliance,evaluate_pack | tail -1)
  printf 'TIP_GPU_WORKER_TOKEN=%s\n' "$TOKEN" >> "$ENV"
fi
echo "Installed. Sign in at the web app with $EMAIL. The worker token is in $ENV (TIP_GPU_WORKER_TOKEN)."
echo "Next: npm --prefix apps/web ci && npm --prefix apps/web run dev; start Ollama and the worker (HANDOFF.md section 4)."
