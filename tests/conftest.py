import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))


import pytest


@pytest.fixture(autouse=True) # pragma: allowlist secret
def not_a_cloud_vm(monkeypatch):
    """The suite runs on a laptop, in CI, or on a Cloud Agent VM; tests that want cloud behavior say so."""
    monkeypatch.setenv("KYBER_CLOUD", "0")
    monkeypatch.setenv("KYBER_CONFIG_REPO", "none")
