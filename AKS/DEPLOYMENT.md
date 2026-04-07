# AKS Deployment Guide — jenner-measles-mcp

## Overview

The `laser-ai` namespace runs three deployment tiers for `jenner-measles-mcp`:

| Deployment | Service | Purpose |
|---|---|---|
| `jenner-measles-mcp` | `jenner-measles-mcp-svc` | **Legacy** — original deployment; keep running until users migrate |
| `jenner-measles-mcp-prod` | `jenner-measles-mcp-prod-svc` | **Prod** — stable endpoint for migrated users |
| `jenner-measles-mcp-beta` | `jenner-measles-mcp-beta-svc` | **Beta** — staging; all new images land here first |

New images always go to beta first, get validated, then are promoted to prod using the same image tag — no rebuild.

---

## Image Tagging Convention

```
v0.<month>.<day><incrementing_letter>
```

Examples: `v0.3.16a`, `v0.3.16b`, `v0.4.1a`

---

## Deploying a New Version

### 1. Build locally (via docker-compose)

```bash
cd <repo-root>
docker compose build \
  --build-arg SERVER_VERSION=$(git rev-parse --short HEAD) \
  jenner-measles-mcp
```

The built image will be named `jenner-measles-mcp:latest`. The `SERVER_VERSION` build arg
bakes the current git SHA into the container (visible via `version_info()`). Without it,
`server_version` will show as `"unknown"`.

### 2. Tag and push to registry

```bash
docker tag jenner-measles-mcp:latest \
  idm-docker-staging.packages.idmod.org/jenner-measles-mcp:v0.X.XXx

docker push idm-docker-staging.packages.idmod.org/jenner-measles-mcp:v0.X.XXx
```

### 3. Roll out to beta

```bash
kubectl set image deployment/jenner-measles-mcp-beta \
  jenner-measles-mcp-beta=idm-docker-staging.packages.idmod.org/jenner-measles-mcp:v0.X.XXx \
  -n laser-ai --kubeconfig AKS/kube.conf

kubectl rollout status deployment/jenner-measles-mcp-beta \
  -n laser-ai --kubeconfig AKS/kube.conf
```

### 4. Test beta

Port-forward to hit the beta service locally:

```bash
kubectl port-forward svc/jenner-measles-mcp-beta-svc 8001:80 \
  -n laser-ai --kubeconfig AKS/kube.conf
```

Then point your MCP test harness or Claude MCP registration at `localhost:8001`.

### 5. Promote to prod

Once validated:

```bash
./AKS/promote.sh v0.X.XXx
# or with an explicit kubeconfig:
./AKS/promote.sh --kubeconfig AKS/kube.conf v0.X.XXx
```

`promote.sh` will:
- Confirm beta is running the same tag (warns if not)
- Run `kubectl set image` on the prod deployment
- Wait for the rolling update to complete (zero-downtime: `maxUnavailable: 0`)
- Print the image now running in prod

### 6. Rollback prod if needed

```bash
kubectl rollout undo deployment/jenner-measles-mcp-prod \
  -n laser-ai --kubeconfig AKS/kube.conf
```

Up to 5 previous ReplicaSets are retained (`revisionHistoryLimit: 5`).

---

## Retiring the Legacy Deployment

When all users have been pointed at `jenner-measles-mcp-prod-svc`:

```bash
# Remove legacy deployment and service
kubectl delete deployment jenner-measles-mcp -n laser-ai --kubeconfig AKS/kube.conf
kubectl delete svc jenner-measles-mcp-svc -n laser-ai --kubeconfig AKS/kube.conf

# Rename prod service to take the canonical name
kubectl delete svc jenner-measles-mcp-prod-svc -n laser-ai --kubeconfig AKS/kube.conf
# Then update jenner-two-services.yaml: rename jenner-measles-mcp-prod-svc -> jenner-measles-mcp-svc
kubectl apply -f AKS/jenner-two-services.yaml --kubeconfig AKS/kube.conf
```

---

## Quick Reference

```bash
# What's running?
kubectl get deployment -n laser-ai --kubeconfig AKS/kube.conf \
  -o custom-columns='NAME:.metadata.name,IMAGE:.spec.template.spec.containers[0].image,READY:.status.readyReplicas'

# Tail beta logs
kubectl logs -f deployment/jenner-measles-mcp-beta -n laser-ai --kubeconfig AKS/kube.conf

# Tail prod logs
kubectl logs -f deployment/jenner-measles-mcp-prod -n laser-ai --kubeconfig AKS/kube.conf

# Rollback prod
kubectl rollout undo deployment/jenner-measles-mcp-prod -n laser-ai --kubeconfig AKS/kube.conf

# Rollback beta
kubectl rollout undo deployment/jenner-measles-mcp-beta -n laser-ai --kubeconfig AKS/kube.conf

# Rollout history
kubectl rollout history deployment/jenner-measles-mcp-prod -n laser-ai --kubeconfig AKS/kube.conf
```
