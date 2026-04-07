#!/usr/bin/env bash
# promote.sh — promote a validated beta image tag to the prod deployment
#
# Usage:
#   ./promote.sh [--service measles|core] [--kubeconfig <path>] [<image-tag>]
#
# If <image-tag> is omitted, the tag currently running on beta is used.
#
# Examples:
#   ./promote.sh                          # promote measles beta → prod
#   ./promote.sh v1.2.3                   # promote measles, specific tag
#   ./promote.sh --service core           # promote core beta → prod
#   ./promote.sh --service core v0.4.7a   # promote core, specific tag
#   ./promote.sh --kubeconfig /path/to/kube.conf v1.2.3
#
# Rollback (if something goes wrong after promotion):
#   kubectl rollout undo deployment/jenner-measles-mcp-prod -n laser-ai
#   kubectl rollout undo deployment/jenner-mcp-prod -n laser-ai

set -euo pipefail

NAMESPACE="laser-ai"
REGISTRY="idm-docker-staging.packages.idmod.org"
SERVICE="measles"
KUBECONFIG_PATH="${KUBECONFIG:-$(dirname "$0")/kube.conf}"
TAG=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --service)     SERVICE="$2";         shift 2 ;;
    --kubeconfig)  KUBECONFIG_PATH="$2"; shift 2 ;;
    *)             TAG="$1";             shift ;;
  esac
done

case "$SERVICE" in
  measles)
    IMAGE_NAME="jenner-measles-mcp"
    PROD_DEPLOYMENT="jenner-measles-mcp-prod"
    BETA_DEPLOYMENT="jenner-measles-mcp-beta"
    ;;
  core)
    IMAGE_NAME="laser/jenner-mcp"
    PROD_DEPLOYMENT="jenner-mcp-prod"
    BETA_DEPLOYMENT="jenner-mcp-beta"
    ;;
  *)
    echo "Unknown service: $SERVICE (expected 'measles' or 'core')" >&2
    exit 1
    ;;
esac

if [[ -z "$TAG" ]]; then
  echo "==> No tag specified -- reading current beta image..."
  BETA_FULL=$(KUBECONFIG="$KUBECONFIG_PATH" kubectl get deployment "$BETA_DEPLOYMENT" \
    -n "$NAMESPACE" \
    -o jsonpath='{.spec.template.spec.containers[0].image}')
  TAG="${BETA_FULL##*:}"
  echo "    Detected beta tag: $TAG"
fi

FULL_IMAGE="${REGISTRY}/${IMAGE_NAME}:${TAG}"
CONTAINER_NAME="${PROD_DEPLOYMENT}"

echo "==> Checking beta is running the same tag..."
BETA_IMAGE=$(KUBECONFIG="$KUBECONFIG_PATH" kubectl get deployment "$BETA_DEPLOYMENT" \
  -n "$NAMESPACE" \
  -o jsonpath='{.spec.template.spec.containers[0].image}')
echo "    Beta image : $BETA_IMAGE"
echo "    Promoting  : $FULL_IMAGE"

if [[ "$BETA_IMAGE" != "$FULL_IMAGE" ]]; then
  echo ""
  echo "WARNING: beta is running '$BETA_IMAGE', not '$FULL_IMAGE'."
  echo "         Continue anyway? [y/N]"
  read -r answer
  if [[ "$answer" != "y" && "$answer" != "Y" ]]; then
    echo "Aborted."
    exit 1
  fi
fi

echo ""
echo "==> Promoting $FULL_IMAGE to prod..."
KUBECONFIG="$KUBECONFIG_PATH" kubectl set image \
  deployment/"$PROD_DEPLOYMENT" \
  "${CONTAINER_NAME}=${FULL_IMAGE}" \
  -n "$NAMESPACE"

echo "==> Waiting for rollout to complete..."
KUBECONFIG="$KUBECONFIG_PATH" kubectl rollout status \
  deployment/"$PROD_DEPLOYMENT" \
  -n "$NAMESPACE" \
  --timeout=120s

echo "==> Updating current-image-tag annotation..."
KUBECONFIG="$KUBECONFIG_PATH" kubectl annotate deployment "$PROD_DEPLOYMENT" \
  -n "$NAMESPACE" \
  "deployment.kubernetes.io/current-image-tag=${TAG}" \
  --overwrite

echo ""
echo "==> Prod deployment now running:"
KUBECONFIG="$KUBECONFIG_PATH" kubectl get deployment "$PROD_DEPLOYMENT" \
  -n "$NAMESPACE" \
  -o jsonpath='    {.spec.template.spec.containers[0].image}{"\n"}'

echo ""
echo "Done. To rollback: kubectl rollout undo deployment/$PROD_DEPLOYMENT -n $NAMESPACE"
