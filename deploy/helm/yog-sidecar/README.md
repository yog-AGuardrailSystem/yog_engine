# yog-sidecar Helm Chart (U4)

Hardened Helm chart for deploying the YOG sidecar with **persistent audit log storage (PVC)**, non-root security context, read-only root filesystem, explicit immutable image tags (never `:latest`), and Secret-mounted TLS/auth credentials.

## Quickstart

```bash
# 1. Create ConfigMaps and Secrets (never commit real secrets or bundles)
kubectl create configmap yog-bundle --from-file=current.yogb=./current.yogb
kubectl create configmap yog-public-keys --from-file=main.pub=./main.pub
kubectl create secret tls yog-sidecar-tls --cert=tls.crt --key=tls.key
kubectl create secret generic yog-admin-tokens --from-file=tokens.json=./tokens.json

# 2. Install
helm install yog deploy/helm/yog-sidecar \
  --set image.tag=1.0.0 \
  --set tls.enabled=true \
  --set tls.secretName=yog-sidecar-tls \
  --set auth.tokenSecretName=yog-admin-tokens

# 3. Upgrade
helm upgrade yog deploy/helm/yog-sidecar --set image.tag=1.0.0

# 4. Verify audit logs survive pod restart
kubectl rollout restart deployment/yog-yog-sidecar
kubectl rollout status deployment/yog-yog-sidecar
kubectl exec deploy/yog-yog-sidecar -- python -m yog_platform audit verify /audit/audit.log
```

## Image Verification & SBOM

```bash
cosign verify ghcr.io/yog-aguardrailsystem/yog-sidecar:1.0.0 \
  --certificate-identity-regexp="https://github.com/yog-AGuardrailSystem/yog_engine/.*" \
  --certificate-oidc-issuer="https://token.actions.githubusercontent.com"

syft ghcr.io/yog-aguardrailsystem/yog-sidecar:1.0.0 -o spdx-json > sbom.spdx.json
```

## Verification Status (Windows laptop)

- **Structurally tested:** `tests/platform/test_u4_helm_and_docker.py`.
- **NOT VERIFIED locally:** `docker build` (Docker Desktop daemon stopped), `helm install/upgrade` (`helm`/`kind` not installed). Run on a host/CI runner with Docker + `helm` + `kind` before release.
