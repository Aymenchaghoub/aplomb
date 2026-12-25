#!/usr/bin/env bash
# Start the image and wait for the interface and the API. Fail if they never answer.
# Usage: docker/check-image.sh IMAGE [TIMEOUT_SECONDS]
#
# Only the HTTP answers count: a running container proves nothing.
set -euo pipefail

image=${1:?usage: $0 IMAGE [TIMEOUT_SECONDS]}
timeout=${2:-60}

container=$(docker create --pull never --init --read-only --tmpfs /tmp --cap-drop ALL \
  --publish 127.0.0.1::8400 "$image")
trap 'docker rm --force --volumes "$container" >/dev/null' EXIT
# A failed start is reported by the loop below, with the logs.
docker start "$container" >/dev/null || true

deadline=$((SECONDS + timeout))
while ((SECONDS < deadline)); do
  if [[ $(docker inspect --format '{{.State.Running}}' "$container") != true ]]; then
    break
  fi
  if address=$(docker port "$container" 8400/tcp) &&
    articles=$(curl --fail --silent --max-time 5 "http://$address/api/articles") &&
    page=$(curl --fail --silent --max-time 5 "http://$address/") &&
    [[ $articles == "[]" && $page == *"<title>Aplomb"* ]]; then
    echo "The interface and the API answer after ${SECONDS}s."
    exit 0
  fi
  sleep 1
done

echo "The image did not answer (container: $(docker inspect --format '{{.State.Status}}, exit code {{.State.ExitCode}}' "$container"), waited ${SECONDS}s)." >&2
docker logs --tail 40 "$container" >&2
exit 1
