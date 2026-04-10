# AKS Deployment Guide

## Services

All deployments run in the `laser-ai` namespace. Each service gets its own
LoadBalancer IP — endpoints are separated by IP, not path.

### jenner-measles-mcp (laser-measles)

| Deployment | Service | Purpose |
|---|---|---|
| `jenner-measles-mcp` | `jenner-measles-mcp-svc` | **Legacy** — keep until users migrate |
| `jenner-measles-mcp-prod` | `jenner-measles-mcp-prod-svc` | **Prod** — stable endpoint |
| `jenner-measles-mcp-beta` | `jenner-measles-mcp-beta-svc` | **Beta** — staging |

Registry path: `idm-docker-staging.packages.idmod.org/jenner-measles-mcp`

### jenner-mcp (laser-core)

| Deployment | Service | Purpose |
|---|---|---|
| `jenner-mcp` | `jenner-mcp-svc` | **Legacy** — keep until users migrate |
| `jenner-mcp-prod` | `jenner-mcp-prod-svc` | **Prod** — stable endpoint |
| `jenner-mcp-beta` | `jenner-mcp-beta-svc` | **Beta** — staging |

Registry path: `idm-docker-staging.packages.idmod.org/jenner-mcp`

---

## Image Tagging Convention

```
v0.<month>.<day><incrementing_letter>
```

Examples: `v0.3.16a`, `v0.4.7a`

---

## Deploying a New Version

### 1. Build locally

```bash
make build-measles
make build-core
```

The docs version is extracted automatically from the source at ingest time
(`Release X.Y.Z` from the PDF cover page for laser-core; `**laser-measles version: X.Y.Z**`
from the header of `combined_mkdocs.md` for laser-measles). It is written to
`ingest_metadata.json` alongside the vectorstore and surfaced by `version_info`.

### 2. Tag and push to registry

```bash
make push-measles TAG=v0.X.XXx
make push-core    TAG=v0.X.XXx
```

### 3. Roll out to beta

Beta uses a pinned tag (no `:latest`) — always deploy with an explicit tag:

```bash
# measles
kubectl set image deployment/jenner-measles-mcp-beta \
  jenner-measles-mcp-beta=idm-docker-staging.packages.idmod.org/jenner-measles-mcp:v0.X.XXx \
  -n laser-ai --kubeconfig AKS/kube.conf
kubectl rollout status deployment/jenner-measles-mcp-beta -n laser-ai --kubeconfig AKS/kube.conf

# core
kubectl set image deployment/jenner-mcp-beta \
  jenner-mcp-beta=idm-docker-staging.packages.idmod.org/jenner-mcp:v0.X.XXx \
  -n laser-ai --kubeconfig AKS/kube.conf
kubectl rollout status deployment/jenner-mcp-beta -n laser-ai --kubeconfig AKS/kube.conf
```

### 4. Test beta

Port-forward to hit the beta service locally:

```bash
# measles beta → localhost:8001
kubectl port-forward svc/jenner-measles-mcp-beta-svc 8001:80 \
  -n laser-ai --kubeconfig AKS/kube.conf

# core beta → localhost:8002
kubectl port-forward svc/jenner-mcp-beta-svc 8002:80 \
  -n laser-ai --kubeconfig AKS/kube.conf
```

Run the test suite against beta:

```bash
bash tests/run_suite.sh --suite measles --server http://localhost:8001/mcp
bash tests/run_suite.sh --suite core    --server http://localhost:8002/mcp
```

### 5. Promote to prod

```bash
./AKS/promote.sh --service measles v0.X.XXx
./AKS/promote.sh --service core    v0.X.XXx
```

`promote.sh` will:
- Confirm beta is running the same tag (warns if not)
- Run `kubectl set image` on the prod deployment
- Wait for the rolling update to complete (zero-downtime: `maxUnavailable: 0`)
- Print the image now running in prod

### 6. Rollback prod if needed

```bash
kubectl rollout undo deployment/jenner-measles-mcp-prod -n laser-ai --kubeconfig AKS/kube.conf
kubectl rollout undo deployment/jenner-mcp-prod          -n laser-ai --kubeconfig AKS/kube.conf
```

Up to 5 previous ReplicaSets are retained (`revisionHistoryLimit: 5`).

---

## Quick Reference

```bash
# What's running?
kubectl get deployment -n laser-ai --kubeconfig AKS/kube.conf \
  -o custom-columns='NAME:.metadata.name,IMAGE:.spec.template.spec.containers[0].image,READY:.status.readyReplicas'

# Tail logs
kubectl logs -f deployment/jenner-measles-mcp-beta -n laser-ai --kubeconfig AKS/kube.conf
kubectl logs -f deployment/jenner-mcp-beta          -n laser-ai --kubeconfig AKS/kube.conf

# Rollout history
kubectl rollout history deployment/jenner-mcp-prod -n laser-ai --kubeconfig AKS/kube.conf
```

---

## Retiring the Legacy Deployments

When all users have migrated to `*-prod-svc`:

```bash
kubectl delete deployment jenner-measles-mcp -n laser-ai --kubeconfig AKS/kube.conf
kubectl delete svc jenner-measles-mcp-svc    -n laser-ai --kubeconfig AKS/kube.conf

kubectl delete deployment jenner-mcp -n laser-ai --kubeconfig AKS/kube.conf
kubectl delete svc jenner-mcp-svc    -n laser-ai --kubeconfig AKS/kube.conf
```
