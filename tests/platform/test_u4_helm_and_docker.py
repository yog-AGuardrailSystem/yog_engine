"""Structural verification for U4 Dockerfile and Helm chart."""
from __future__ import annotations

from pathlib import Path

import pytest

yaml = pytest.importorskip("yaml")

ROOT = Path(__file__).resolve().parents[2]
DOCKERFILE = ROOT / "deploy" / "Dockerfile"
CHART_DIR = ROOT / "deploy" / "helm" / "yog-sidecar"


def test_dockerfile_is_hardened_and_pinned():
    text = DOCKERFILE.read_text(encoding="utf-8")
    code_lines = [line for line in text.splitlines() if not line.strip().startswith("#")]
    assert "python:3.14-slim" in text
    assert not any(":latest" in line for line in code_lines)
    assert "USER 10001:10001" in text
    assert "HEALTHCHECK" in text
    assert "STOPSIGNAL SIGTERM" in text
    assert "org.opencontainers.image.version" in text
    # No secrets baked in
    for forbidden in ("BEGIN PRIVATE KEY", "ADMIN_TOKEN=", "AWS_SECRET", "PASSWORD="):
        assert forbidden not in text


def test_helm_chart_and_values_defaults():
    chart = yaml.safe_load((CHART_DIR / "Chart.yaml").read_text(encoding="utf-8"))
    values = yaml.safe_load((CHART_DIR / "values.yaml").read_text(encoding="utf-8"))

    assert chart["name"] == "yog-sidecar"
    assert chart["version"] == "1.0.0"
    assert chart["appVersion"] == "1.0.0"

    assert values["image"]["tag"] != "latest"
    assert values["image"]["tag"] == "1.0.0"
    assert values["persistence"]["enabled"] is True
    assert values["persistence"]["size"]

    pod_sec = values["podSecurityContext"]
    assert pod_sec["runAsNonRoot"] is True
    assert pod_sec["runAsUser"] == 10001

    sec = values["securityContext"]
    assert sec["readOnlyRootFilesystem"] is True
    assert sec["allowPrivilegeEscalation"] is False
    assert "ALL" in sec["capabilities"]["drop"]

    res = values["resources"]
    assert res["requests"]["cpu"] and res["requests"]["memory"]
    assert res["limits"]["cpu"] and res["limits"]["memory"]


def test_helm_templates_enforce_pvc_and_no_embedded_secrets():
    deployment = (CHART_DIR / "templates" / "deployment.yaml").read_text(encoding="utf-8")
    pvc = (CHART_DIR / "templates" / "pvc.yaml").read_text(encoding="utf-8")
    helpers = (CHART_DIR / "templates" / "_helpers.tpl").read_text(encoding="utf-8")
    service = (CHART_DIR / "templates" / "service.yaml").read_text(encoding="utf-8")

    assert "kind: PersistentVolumeClaim" in pvc
    assert "persistentVolumeClaim:" in deployment
    assert "claimName:" in deployment
    assert "mountPath: /audit" in deployment
    assert "readinessProbe:" in deployment
    assert "livenessProbe:" in deployment
    assert "path: /healthz" in deployment
    assert "automountServiceAccountToken: false" in deployment
    assert 'fail "image.tag must be an explicit version' in helpers
    assert "kind: Service" in service

    # Ensure no private keys or hardcoded tokens appear anywhere in chart files
    for path in CHART_DIR.rglob("*"):
        if path.is_file():
            content = path.read_text(encoding="utf-8")
            assert "BEGIN PRIVATE KEY" not in content
            assert "BEGIN RSA PRIVATE KEY" not in content
            assert "BEGIN EC PRIVATE KEY" not in content
