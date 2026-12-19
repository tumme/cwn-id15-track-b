#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
ENV_FILE="$ROOT/test/.env.bughunt-run"
PORT="${WEB_PORT:-3430}"
BASE="${BASE_URL:-http://127.0.0.1:$PORT}"
COMPOSE=(docker compose -f "$ROOT/app/docker-compose.yml")
cleanup() {
  "${COMPOSE[@]}" --env-file "$ROOT/app/.env.example" up -d --build >/dev/null 2>&1 || true
  curl -fsS -X POST -H 'X-Test-Key: hw-test-key' "$BASE/api/test/reset" >/dev/null 2>&1 || true
  python3 -c 'import os,sys; os.unlink(sys.argv[1]) if os.path.exists(sys.argv[1]) else None' "$ENV_FILE"
}
cp "$ROOT/app/.env.example" "$ENV_FILE"
sed -i 's/^BUG_MODE=0$/BUG_MODE=1/' "$ENV_FILE"
trap cleanup EXIT
"${COMPOSE[@]}" --env-file "$ENV_FILE" up -d --build
BASE_URL="$BASE" node "$ROOT/test/e2e/bug-hunt.mjs"
