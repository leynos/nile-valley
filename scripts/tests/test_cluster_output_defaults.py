"""Check the public defaults of the provisioning root."""

from pathlib import Path


def test_kubeconfig_requires_opt_in() -> None:
    """An omitted override must keep credentials out of root outputs."""
    root = Path(__file__).resolve().parents[2] / "infra/clusters/nile-valley-infra-k8s"
    source = (root / "variables.tf").read_text(encoding="utf-8")
    block = source.split('variable "expose_kubeconfig" {')[1].split("}")[0]
    assert "default = false" in " ".join(block.split())
