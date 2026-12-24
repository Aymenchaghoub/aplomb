#!/usr/bin/env bash
# Start the API image and wait for GET /health. Fail if it never answers.
# Usage: docker/check-api-image.sh IMAGE [TIMEOUT_SECONDS]
#
# Only the HTTP answer counts: a running container proves nothing, because uvicorn
# restarts its workers when they crash at startup.
set -euo pipefail

image=${1:?usage: $0 IMAGE [TIMEOUT_SECONDS]}
timeout=${2:-120}

container=$(docker create --pull never --publish 127.0.0.1::8000 "$image")
trap 'docker rm --force "$container" >/dev/null' EXIT
# A failed start is reported by the loop below, with the logs.
docker start "$container" >/dev/null || true

deadline=$((SECONDS + timeout))
while ((SECONDS < deadline)); do
  if [[ $(docker inspect --format '{{.State.Running}}' "$container") != true ]]; then
    break
  fi
  if address=$(docker port "$container" 8000/tcp) &&
    body=$(curl --fail --silent --max-time 5 "http://$address/health") &&
    [[ $body == '{"status":"ok"}' ]]; then
    echo "The API answers on /health after ${SECONDS}s."
    exit 0
  fi
  sleep 1
done

echo "The API image did not answer on /health (container: $(docker inspect --format '{{.State.Status}}, exit code {{.State.ExitCode}}' "$container"), waited ${SECONDS}s)." >&2
docker logs --tail 40 "$container" >&2
exit 1
