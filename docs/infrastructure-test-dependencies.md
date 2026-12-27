# Infrastructure test dependency checklist

The Go-based infrastructure test suites rely on external command-line tools.
When those binaries are absent, or when incompatible versions are installed,
tests can skip silently and reduce coverage. To address this requirement the
repository provides a small pre-flight validator:

```bash
make check-test-deps
```

The target executes `scripts/check_test_dependencies.py` and fails early when
required tools are missing or below the minimum supported version. Operators
should run it locally before `make doks-test`, `make fluxcd-test`,
`make vault-appliance-test`, or `make dev-cluster-test` to confirm that the
environment is ready. Continuous Integration (CI) pipelines should add the same
step before invoking the infrastructure test matrix.

## Required binaries

Regenerate the table below with:

```bash
./scripts/check_test_dependencies.py --emit-markdown
```

| Tool       | Minimum version        | Purpose                                   |
| ---------- | ---------------------- | ----------------------------------------- |
| `tofu`     | 1.7.0                  | OpenTofu CLI for Terraform plan execution |
| `conftest` | 0.45.0 (OPA >= 0.59.0) | Policy testing via Open Policy Agent      |

The policy suites use Rego v1 syntax (via `import rego.v1`). Ensure that the
installed `conftest` binary embeds an Open Policy Agent (OPA) release that
supports it (OPA >= 0.59.0).

If the script reports a missing dependency, install the binary via the system
package manager or follow the instructions in the tool's official
documentation. After installation, rerun `make check-test-deps` to confirm that
the environment satisfies the version constraints.

## DOKS lifecycle against DigitalPuddle

Run `make test-doks-simulator` with Git, tar, Bash, Bun, OpenTofu, curl and jq.
The test fetches a pinned DigitalPuddle revision and the locked provider. It
uses a loopback endpoint and a synthetic token. No DigitalOcean account or
remote state is required. The test copies the module into a temporary root and
relaxes destruction protection only there.

The provider creates a cluster, reads credentials, plans again with no changes
and destroys the cluster. The test checks the kubeconfig endpoint, worker
journal and leak report. The default fixture has no Kubernetes API. For a live
Ready node check, run the following with kind, kubectl and rootless Podman in a
systemd user session with cgroup delegation.

```sh
DOKS_DRIVER=kind make test-doks-simulator
```

This opt-in test needs network access for dependencies. It runs separately from
the offline script suite and from cloud-backed infrastructure tests.
