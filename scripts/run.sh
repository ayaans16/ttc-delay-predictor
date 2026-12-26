#!/usr/bin/env bash
# Build the image and run it inside a detached GNU screen session.
# Attach with `screen -r ttc`, detach again with Ctrl-a d.
#
# NETWORK=infra_default ./scripts/run.sh   join an existing Docker network (e.g. behind Caddy), no published port
# ./scripts/run.sh                         publish on 127.0.0.1:$PORT instead (e.g. behind host nginx)
# NO_BUILD=1 ./scripts/run.sh              use an image that's already loaded (built elsewhere)
set -euo pipefail
cd "$(dirname "$0")/.."

NAME="${NAME:-ttc}"
PORT="${PORT:-8010}"
NETWORK="${NETWORK:-}"

if [ ! -f models/model.joblib ]; then
  echo "models/model.joblib is missing. Train locally (python -m ttc.train) and deploy again." >&2
  exit 1
fi

if [ -z "${NO_BUILD:-}" ]; then
  docker build -t ttc-delay-predictor .
elif ! docker image inspect ttc-delay-predictor >/dev/null 2>&1; then
  echo "NO_BUILD is set but there's no ttc-delay-predictor image on this machine." >&2
  exit 1
fi

screen -S "$NAME" -X quit >/dev/null 2>&1 || true
docker rm -f "$NAME" >/dev/null 2>&1 || true

if [ -n "$NETWORK" ]; then
  screen -dmS "$NAME" docker run --rm --name "$NAME" --network "$NETWORK" -e PORT="$PORT" ttc-delay-predictor
  where="$NAME:$PORT on network $NETWORK"
else
  screen -dmS "$NAME" docker run --rm --name "$NAME" -e PORT="$PORT" -p "127.0.0.1:$PORT:$PORT" ttc-delay-predictor
  where="127.0.0.1:$PORT"
fi

for _ in $(seq 1 30); do
  if docker exec "$NAME" python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:$PORT/healthz', timeout=3)" >/dev/null 2>&1; then
    echo "up on $where (screen session: $NAME)"
    exit 0
  fi
  sleep 1
done
echo "container didn't become healthy; check it with: screen -r $NAME" >&2
exit 1
