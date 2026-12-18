#!/bin/bash
# ClearBid on this Mac: start, stop or check everything with one command.
#
#   ./clearbid.sh start     database and server (Docker), the web portal, the document reader; opens the browser
#   ./clearbid.sh stop      stops all three (your tenders and files are kept)
#   ./clearbid.sh status    what is running
#   ./clearbid.sh logs      the last lines of the web portal and document reader logs
#
# The portal is at http://localhost:5173. Logs and process ids go to .data/logs (never committed).
set -u
cd "$(dirname "$0")" || exit 1
ROOT="$(pwd)"
LOGS="$ROOT/.data/logs"
COMPOSE=(docker compose -f deploy/compose.yaml --env-file deploy/.env)
PORTAL="http://localhost:5173"
HUB="http://127.0.0.1:8000/api/v1/auth/options"
mkdir -p "$LOGS"

say() { printf '%s\n' "$*"; }
running() { [ -f "$1" ] && kill -0 "$(cat "$1")" 2>/dev/null; }
env_value() { grep -E "^$1=" deploy/.env | tail -1 | cut -d= -f2- | sed -e 's/^[[:space:]]*//' -e 's/[[:space:]]*$//' -e 's/^"\(.*\)"$/\1/'; }

start_docker() {
  if ! docker info >/dev/null 2>&1; then
    say "Starting Docker Desktop..."
    open -a Docker
    for _ in $(seq 1 60); do docker info >/dev/null 2>&1 && break; sleep 2; done
    docker info >/dev/null 2>&1 || { say "Docker did not start. Open Docker Desktop yourself and run this again."; exit 1; }
  fi
  say "Starting the database and server..."
  "${COMPOSE[@]}" up -d db api >/dev/null || { say "The server did not start. Run: ${COMPOSE[*]} logs api"; exit 1; }
  for _ in $(seq 1 60); do curl -sf "$HUB" >/dev/null && break; sleep 2; done
  curl -sf "$HUB" >/dev/null || { say "The server is not answering. Run: ${COMPOSE[*]} logs api"; exit 1; }
  say "  server ready"
}

start_web() {
  if lsof -iTCP:5173 -sTCP:LISTEN >/dev/null 2>&1; then say "  web portal already running"; return; fi
  say "Starting the web portal..."
  nohup npm --prefix apps/web run dev -- --port 5173 --strictPort >"$LOGS/web.log" 2>&1 &
  echo $! >"$LOGS/web.pid"
  for _ in $(seq 1 30); do curl -sf "$PORTAL" >/dev/null && break; sleep 1; done
  curl -sf "$PORTAL" >/dev/null && say "  web portal ready" || say "  web portal is slow to start; see ./clearbid.sh logs"
}

start_worker() {
  if running "$LOGS/worker.pid" || pgrep -f "python.*-m worker --loop" >/dev/null; then say "  document reader already running"; return; fi
  local token; token="$(env_value TIP_GPU_WORKER_TOKEN)"
  [ -n "$token" ] || { say "  TIP_GPU_WORKER_TOKEN is missing from deploy/.env, so documents will not be read"; return; }
  say "Starting the document reader..."
  TIP_WORKER_TOKEN="$token" TIP_HUB_URL=http://127.0.0.1:8000 TIP_WORKER_NAME=laptop-worker PYTHONPATH=intelligence \
    nohup .venv/bin/python -u -m worker --loop >"$LOGS/worker.log" 2>&1 &
  echo $! >"$LOGS/worker.pid"
  sleep 2
  running "$LOGS/worker.pid" && say "  document reader ready" || say "  document reader stopped at once; see ./clearbid.sh logs"
}

stop_pid() {  # $1 pid file, $2 name, $3 pattern for a copy started another way
  local stopped=0
  if running "$1"; then pkill -TERM -P "$(cat "$1")" 2>/dev/null; kill "$(cat "$1")" 2>/dev/null; stopped=1; fi
  rm -f "$1"
  if [ -n "${3:-}" ] && pgrep -f "$3" >/dev/null; then pkill -f "$3"; stopped=1; fi
  [ $stopped = 1 ] && say "  $2 stopped" || say "  $2 was not running"
}

case "${1:-start}" in
  start)
    start_docker
    start_web
    start_worker
    say ""
    say "ClearBid is running at $PORTAL"
    open "$PORTAL" 2>/dev/null
    ;;
  stop)
    say "Stopping ClearBid..."
    stop_pid "$LOGS/worker.pid" "document reader" "python.*-m worker --loop"
    stop_pid "$LOGS/web.pid" "web portal" "vite.*--port 5173"
    "${COMPOSE[@]}" stop api db >/dev/null 2>&1 && say "  database and server stopped"
    ;;
  status)
    curl -sf "$HUB" >/dev/null && say "server:          running" || say "server:          stopped"
    curl -sf "$PORTAL" >/dev/null && say "web portal:      running ($PORTAL)" || say "web portal:      stopped"
    { running "$LOGS/worker.pid" || pgrep -f "python.*-m worker --loop" >/dev/null; } && say "document reader: running" || say "document reader: stopped"
    ;;
  logs)
    say "--- web portal ($LOGS/web.log)"; tail -n 15 "$LOGS/web.log" 2>/dev/null
    say "--- document reader ($LOGS/worker.log)"; tail -n 15 "$LOGS/worker.log" 2>/dev/null
    say "--- server: ${COMPOSE[*]} logs --tail 30 api"
    ;;
  *) say "Use: ./clearbid.sh start | stop | status | logs"; exit 1 ;;
esac
