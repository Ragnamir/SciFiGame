#!/usr/bin/env bash
# Launch the built game: game server + client dev-server (serving dist/).
# Usage: ./run.sh [--no-build]
#   --no-build  skip rebuilding the client and server jar
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BS_PORT="${BS_PORT:-8080}"
CLIENT_PORT="${CLIENT_PORT:-5173}"

BUILD=1
for arg in "$@"; do
  case "$arg" in
    --no-build) BUILD=0 ;;
    *) echo "unknown option: $arg" >&2; exit 2 ;;
  esac
done

if [ "$BUILD" = 1 ]; then
  echo "==> assets: bake manifest"
  (cd "$ROOT" && python3 game/asset_board.py --bake)
  echo "==> server: package"
  (cd "$ROOT/server" && mvn -q -DskipTests package)
  echo "==> client: build"
  (cd "$ROOT/client" && npm run build)
fi

if [ ! -f "$ROOT/server/target/platformer-server-0.1.0-SNAPSHOT.jar" ]; then
  echo "missing server jar; run without --no-build" >&2
  exit 1
fi

PIDS=()
cleanup() {
  for pid in "${PIDS[@]}"; do kill "$pid" 2>/dev/null || true; done
}
trap cleanup EXIT INT TERM

echo "==> server: starting on :$BS_PORT (cwd $ROOT)"
(cd "$ROOT" && PORT="$BS_PORT" java -jar server/target/platformer-server-0.1.0-SNAPSHOT.jar) &
PIDS+=($!)

for i in $(seq 1 40); do
  if curl -fsS "http://localhost:$BS_PORT/healthz" >/dev/null 2>&1; then break; fi
  sleep 0.5
done
curl -fsS "http://localhost:$BS_PORT/healthz" >/dev/null || { echo "server failed to start" >&2; exit 1; }

echo "==> client: starting on :$CLIENT_PORT"
DIST=1 PORT="$CLIENT_PORT" BACKEND="http://localhost:$BS_PORT" OPEN=0 \
  node "$ROOT/client/tools/dev-server.mjs" &
PIDS+=($!)

echo
echo "Open http://localhost:$CLIENT_PORT  (Ctrl+C to stop)"
wait -n
