#!/usr/bin/env bash
#
# delete_runtime.sh — Tear down deployed capability-arbitrator surfaces.
#
# Usage:
#   ./scripts/delete_runtime.sh [target]
#
#   target = agent_runtime  (default)  Delete the Vertex AI Agent Runtime (reasoningEngine)
#            cloud_run                  Delete the Cloud Run service
#            all                        Delete both
#
# Notes:
#   - Cloud Run already scales to zero at idle; deleting only matters for a
#     truly zero-footprint teardown.
#   - This does NOT delete the GOOGLE_API_KEY secret, the Artifact Registry
#     repo, or the source bucket (all negligible cost; kept so a redeploy is
#     fast). Remove those manually if you want a fully clean slate.
#
# Environment:
#   GOOGLE_CLOUD_PROJECT     (required) project id or number
#   GOOGLE_CLOUD_LOCATION    (optional) region, default us-west1
#   AGENT_RUNTIME_ENGINE_ID  (required for agent_runtime/all) reasoningEngine id
set -euo pipefail

PROJECT="${GOOGLE_CLOUD_PROJECT:?Set GOOGLE_CLOUD_PROJECT to your Google Cloud project}"
LOCATION="${GOOGLE_CLOUD_LOCATION:-us-west1}"

# --- Agent Runtime ---
ENGINE="${AGENT_RUNTIME_ENGINE_ID:-}"

# --- Cloud Run ---
CR_SERVICE_NAME="capability-arbitrator"

TARGET="${1:-agent_runtime}"

delete_agent_runtime() {
  if [[ -z "${ENGINE}" ]]; then
    echo "Set AGENT_RUNTIME_ENGINE_ID to the reasoningEngine id to delete." >&2
    exit 1
  fi
  echo "=== Deleting Agent Runtime (reasoningEngine ${ENGINE}) ==="
  local access_token
  access_token=$(gcloud auth print-access-token)
  curl -X DELETE \
    -H "Authorization: Bearer ${access_token}" \
    "https://${LOCATION}-aiplatform.googleapis.com/v1/projects/${PROJECT}/locations/${LOCATION}/reasoningEngines/${ENGINE}?force=true"
  echo
  echo "Agent Runtime delete request sent."
}

delete_cloud_run() {
  echo "=== Deleting Cloud Run service (${CR_SERVICE_NAME} in ${PROJECT}/${LOCATION}) ==="
  gcloud run services delete "${CR_SERVICE_NAME}" \
    --project="${PROJECT}" \
    --region="${LOCATION}" \
    --quiet
  echo "Cloud Run service deleted."
}

case "${TARGET}" in
  agent_runtime)
    delete_agent_runtime
    ;;
  cloud_run)
    delete_cloud_run
    ;;
  all)
    delete_agent_runtime
    delete_cloud_run
    ;;
  *)
    echo "Unknown target: '${TARGET}'. Use: agent_runtime | cloud_run | all" >&2
    exit 1
    ;;
esac
