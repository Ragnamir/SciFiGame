#!/usr/bin/env bash
# Stop the game server and client dev-server started by run.sh.
set -euo pipefail

stop() {
  local name="$1" pattern="$2"
  local pids
  pids=$(pgrep -f "$pattern" || true)
  if [ -z "$pids" ]; then
    echo "==> $name: not running"
    return
  fi
  echo "==> $name: stopping $pids"
  kill $pids 2>/dev/null || true
  for _ in $(seq 1 20); do
    pgrep -f "$pattern" >/dev/null || return
    sleep 0.5
  done
  echo "==> $name: forcing"
  pkill -9 -f "$pattern" 2>/dev/null || true
}

stop "server" "platformer-server-0.1.0-SNAPSHOT.jar"
stop "client" "client/tools/dev-server.mjs"

echo "stopped"
