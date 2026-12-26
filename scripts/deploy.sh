#!/usr/bin/env bash
# Copy the code and trained model to the server, then rebuild and restart there.
#   DEPLOY_HOST=user@your-vps ./scripts/deploy.sh
#   DEPLOY_HOST=user@your-vps NETWORK=infra_default ./scripts/deploy.sh   (join an existing Docker network)
#   LOCAL_BUILD=1 DEPLOY_HOST=...                                         (build here, send the image over ssh)
set -euo pipefail
cd "$(dirname "$0")/.."

HOST="${DEPLOY_HOST:?set DEPLOY_HOST=user@server or an ssh alias}"
DIR="${DEPLOY_DIR:-ttc-delay-predictor}"

if [ ! -f models/model.joblib ]; then
  echo "Train first: python -m ttc.train" >&2
  exit 1
fi

rsync -az --delete \
  --exclude .git --exclude .venv --exclude data --exclude __pycache__ --exclude .pytest_cache \
  --exclude frontend/node_modules --exclude frontend/.next --exclude frontend/out \
  ./ "$HOST:$DIR/"

NO_BUILD=""
if [ -n "${LOCAL_BUILD:-}" ]; then
  # build on this machine for the server's CPU, then stream the image to it
  ARCH="$(ssh "$HOST" uname -m)"
  case "$ARCH" in
    x86_64) PLATFORM=linux/amd64 ;;
    aarch64|arm64) PLATFORM=linux/arm64 ;;
    *) echo "unknown server architecture: $ARCH" >&2; exit 1 ;;
  esac
  docker buildx build --platform "$PLATFORM" -t ttc-delay-predictor --load .
  docker save ttc-delay-predictor | gzip | ssh "$HOST" "gunzip | docker load"
  NO_BUILD=1
fi

ssh "$HOST" "cd $DIR && NETWORK='${NETWORK:-}' NO_BUILD='$NO_BUILD' ./scripts/run.sh"
