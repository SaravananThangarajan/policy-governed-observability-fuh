#!/usr/bin/env bash
# WP2 (v1.1.0): run the FHIR round trip against a fresh local HAPI FHIR R4 server.
# Requires Docker (e.g. Docker Desktop on macOS) and Python 3.10+.
# Synthetic data only. The server runs locally and is removed afterwards.
#
# Usage (from the repository root):   bash scripts/run_hapi_roundtrip.sh
# Reproducibility: the exact image digest (sha256) and the server's self-reported
# software version are recorded with the results. To rerun on the identical image:
#   HAPI_IMAGE=hapiproject/hapi@sha256:<digest from docker_image.txt> bash scripts/run_hapi_roundtrip.sh
set -euo pipefail

IMAGE="${HAPI_IMAGE:-hapiproject/hapi:latest}"
NAME="pgo-hapi-roundtrip"
PORT="${HAPI_PORT:-8080}"
BASE="http://127.0.0.1:${PORT}/fhir"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
RUN_OUT="${PGO_RUN_OUT:-outputs}"
[[ -f "$RUN_OUT/results/reference_run.json" && -d "$RUN_OUT/fhir" ]] || { echo "Invalid PGO_RUN_OUT: $RUN_OUT"; exit 2; }
LOGDIR="$RUN_OUT/results/hapi_roundtrip_${STAMP}"
mkdir "$LOGDIR"

echo "== Python environment"
python3 -m venv .venv-roundtrip
# shellcheck disable=SC1091
source .venv-roundtrip/bin/activate
pip install -q -r requirements-v1.1.0.txt

echo "== Starting fresh HAPI server: $IMAGE"
docker rm -f "$NAME" >/dev/null 2>&1 || true
docker pull "$IMAGE" | tail -1
DIGEST="$(docker image inspect --format '{{index .RepoDigests 0}}' "$IMAGE")"
echo "image: $IMAGE" > "$LOGDIR/docker_image.txt"
echo "digest: $DIGEST" >> "$LOGDIR/docker_image.txt"
echo "pinned image digest: $DIGEST"
trap 'docker rm -f "$NAME" >/dev/null 2>&1 || true' EXIT
# Bind to loopback only: the synthetic server is never exposed on the network.
HAPI_CONFIG=()
ADAPTER_ARGS=()
if [ "${HAPI_PRESERVE_PROVENANCE:-0}" = "1" ]; then
  ADAPTER_ARGS=(--hapi-preserve-provenance)
  HAPI_CONFIG=(-e 'SPRING_APPLICATION_JSON={"hapi":{"fhir":{"auto_version_reference_at_paths":["Provenance.target"]}}}')
  echo "provenance configuration: auto_version_reference_at_paths=Provenance.target; resource Meta.extension enabled" >> "$LOGDIR/docker_image.txt"
else
  echo "provenance configuration: default" >> "$LOGDIR/docker_image.txt"
fi
# Use a narrow configuration only when requested; the fidelity check still requires exact historical references.
docker run -d --name "$NAME" -p "127.0.0.1:${PORT}:8080" ${HAPI_CONFIG[@]+"${HAPI_CONFIG[@]}"} "$DIGEST" >/dev/null

echo "== Waiting for $BASE/metadata (up to 5 min)"
for i in $(seq 1 60); do
  if curl -sf "$BASE/metadata" >/dev/null; then echo "server up"; break; fi
  sleep 5
  if [ "$i" -eq 60 ]; then echo "server did not start"; docker logs "$NAME" | tail -50; exit 1; fi
done

echo "== Running round trip (10-30 min)"
set +e
python3 scripts/fhir_server_roundtrip.py --base "$BASE" --out "$RUN_OUT" \
  ${ADAPTER_ARGS[@]+"${ADAPTER_ARGS[@]}"} --report "$LOGDIR/fhir_server_roundtrip.json" 2>&1 | tee "$LOGDIR/console.log"
STATUS=${PIPESTATUS[0]}
set -e
docker logs "$NAME" > "$LOGDIR/hapi_server.log" 2>&1 || true

echo "== Stopping server"
docker rm -f "$NAME" >/dev/null
deactivate
echo "Results in $LOGDIR  (send me fhir_server_roundtrip.json and console.log)"
exit "$STATUS"
