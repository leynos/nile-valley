SHELL := bash
KUBE_VERSION ?= 1.31.0
# Supported DigitalOcean Kubernetes release. Update to a current patch from
# the 1.33.x, 1.32.x or 1.31.x series as listed in the DigitalOcean docs.
# Latest tested patch: https://docs.digitalocean.com/products/kubernetes/releases/
DOKS_KUBERNETES_VERSION ?= 1.33.1-do.3

define ensure_tool
	@command -v $(1) >/dev/null 2>&1 || { \
	  printf "Error: '%s' is required, but not installed\n" "$(1)" >&2; \
	  exit 1; \
	}
endef

# Prefer PATH-installed tools but fall back to `bun x` for ephemeral runs.
# The choice is made inside the script so the recipe stays a single command
# and the tool's exit status reaches Make unaltered.
#
# Parameters:
#   $(1) - command name to execute (e.g. `biome`)
#   $(2) - arguments passed to the command
#   $(3) - optional npm package spec for the Bun fallback
define exec_or_bunx
	$(UV_GATE) script -- scripts/run_bun_tool.py --tool $(1) $(if $(3),--package $(3) ,)-- $(2)
endef

# The gate scripts read their configuration from the environment, so a
# `make <target> VAR=value` override has to reach the child process.
export FLUX_KUBECONFIG_PATH FLUX_GIT_REPOSITORY_URL FLUX_GIT_REPOSITORY_PATH
export FLUX_GIT_REPOSITORY_BRANCH FLUX_POLICY_PARAMS_JSON FLUX_POLICY_DATA
export TRAEFIK_KUBECONFIG_PATH TRAEFIK_ACME_EMAIL TRAEFIK_CLOUDFLARE_SECRET_NAME
export EXTERNAL_DNS_KUBECONFIG_PATH EXTERNAL_DNS_DOMAIN_FILTERS
export EXTERNAL_DNS_TXT_OWNER_ID EXTERNAL_DNS_CLOUDFLARE_SECRET_NAME
export CERT_MANAGER_KUBECONFIG_PATH CERT_MANAGER_ACME_EMAIL
export CERT_MANAGER_NAMECHEAP_SECRET_NAME CERT_MANAGER_VAULT_SERVER
export CERT_MANAGER_VAULT_PKI_PATH CERT_MANAGER_VAULT_TOKEN_SECRET_NAME
export CERT_MANAGER_VAULT_CA_BUNDLE_PEM
export VAULT_ESO_KUBECONFIG_PATH VAULT_ESO_VAULT_ADDRESS VAULT_ESO_CA_BUNDLE_PEM
export VAULT_ESO_APPROLE_ROLE_ID VAULT_ESO_APPROLE_SECRET_ID

MARKDOWNLINT_CLI2_VERSION ?= 0.14.0
# Every uv call goes through the vendored helper, which cleans the environment,
# uses the global uv cache, runs offline first and goes online at most once. See
# https://github.com/leynos/shared-actions/tree/main/uv_gate for the contract.
# Called directly: typos-config-builder at a release tag, which the spelling
# baseline requires.
UV_GATE ?= python3 scripts/uv_gate.py
UV ?= uv
# The helper finds uv on PATH, so a caller's UV=/path/to/uv is honoured by putting
# that uv's directory first on PATH for every recipe.
ifneq ($(findstring /,$(UV)),)
PATH := $(patsubst %/,%,$(dir $(UV))):$(PATH)
endif

# The spelling gate is one pinned command: it regenerates `typos.toml` from the
# live shared dictionary and `typos.local.toml`, runs the pinned Typos binary
# over the tracked Markdown, and enforces the shared phrase policy.
TYPOS_CONFIG_BUILDER_VERSION ?= v0.1.3
TYPOS_CONFIG_BUILDER = $(UV) tool run --python 3.14 \
    --from "git+https://github.com/leynos/typos-config-builder.git@$(TYPOS_CONFIG_BUILDER_VERSION)" \
    typos-config-builder

GO_CACHE_ROOT ?= $(HOME)/.cache/go
GO_TEST_ENV := GOPATH=$(GO_CACHE_ROOT) GOMODCACHE=$(GO_CACHE_ROOT)/pkg/mod GOCACHE=$(GO_CACHE_ROOT)/build

# Place one consolidated PHONY declaration near the top of the file
.PHONY: all clean fmt lint test \
        check-fmt check-test-deps interrogate markdownlint markdownlint-docs mermaid-lint nixie spelling \
        yamllint \
        lint-makefile lint-actions lint-infra conftest tofu doks-test doks-policy fluxcd-test fluxcd-policy \
        vault-appliance-test vault-appliance-policy dev-cluster-test cluster-provision-test scripts-test traefik-test traefik-policy traefik-e2e \
        external-dns-test external-dns-policy vault-eso-test vault-eso-policy cnpg-test cnpg-policy valkey-test valkey-policy platform-render-test

# `make fmt` and `make check-fmt` call mdtablefix directly. `--git` selects the
# Markdown files Git tracks and `--include-untracked` adds the untracked files
# Git does not ignore, so a new document is formatted before it is staged.
# Both modes need mdtablefix 0.6.0 or later; CI pins the version at the
# install-mdtablefix step.
# markdownlint-cli2 on PATH, else the bun global install that the estate uses.
MDLINT ?= $(shell command -v markdownlint-cli2 2>/dev/null || printf '%s' "$$HOME/.bun/bin/markdownlint-cli2")
MDTABLEFIX ?= mdtablefix
MDTABLEFIX_SELECT = --git --include-untracked
MDTABLEFIX_RULES = --wrap --renumber --breaks --ellipsis --fences

all: check-fmt lint test spelling

clean:
	rm -rf node_modules .uv-cache

fmt:
	$(MDTABLEFIX) --in-place $(MDTABLEFIX_SELECT) $(MDTABLEFIX_RULES)
	$(MDLINT) --fix "**/*.md"

lint: yamllint-tracked actionlint
	$(MAKE) interrogate
	$(MAKE) lint-makefile lint-actions lint-infra

# Interrogate measures docstring presence over the Python files it scans under
# INTERROGATE_TARGETS (it skips some path prefixes by default, so check a new
# file against the verbose report). Add a new Python directory to the targets.
INTERROGATE_VERSION ?= 1.7.0
INTERROGATE_TARGETS ?= scripts
# Level 2 prints a MISSED row per undocumented definition, which the
# `interrogate` target fails on: the rounded percentage alone passes a lone gap.
INTERROGATE_FLAGS ?= -vv --no-color --ext pyi --fail-under 100
INTERROGATE = $(UV_GATE) tool --from 'interrogate==$(INTERROGATE_VERSION)' -- interrogate

interrogate:
	@set -euo pipefail; \
	  status=0; \
	  report="$$($(INTERROGATE) $(INTERROGATE_FLAGS) $(INTERROGATE_TARGETS))" || status=$$?; \
	  printf '%s\n' "$$report"; \
	  test "$$status" -eq 0 || exit "$$status"; \
	  found=0; \
	  grep '| *MISSED *|' >/dev/null <<<"$$report" || found=$$?; \
	  if test "$$found" -ne 1; then \
	    printf '%s\n' 'interrogate: undocumented definitions remain (or the MISSED check failed); see above' >&2; \
	    exit 1; \
	  fi

# Validate Makefile style and structure
lint-makefile:
	command -v checkmake >/dev/null || { echo "checkmake is not installed" >&2; exit 1; }
	command -v mbake >/dev/null || { echo "mbake is not installed" >&2; exit 1; }
	checkmake Makefile
	mbake validate Makefile

lint-actions:
	$(UV_GATE) script -- scripts/lint_actions.py

lint-infra:
	$(call ensure_tool,tflint)
	$(call ensure_tool,uvx)
	cd infra/modules/doks && tflint --init && tflint --config .tflint.hcl
	cd infra/clusters/dev && tflint --init && tflint --config .tflint.hcl
	cd infra/clusters/nile-valley-infra-k8s && tflint --init && tflint --config .tflint.hcl
	cd infra/modules/fluxcd && tflint --init && tflint --config .tflint.hcl
	cd infra/modules/vault_appliance && tflint --init && tflint --config .tflint.hcl
	cd infra/modules/traefik && tflint --init && tflint --config .tflint.hcl
	cd infra/modules/external_dns && tflint --init && tflint --config .tflint.hcl
	cd infra/modules/cert_manager && tflint --init && tflint --config .tflint.hcl
	cd infra/modules/vault_eso && tflint --init && tflint --config .tflint.hcl
	cd infra/modules/valkey && tflint --init && tflint --config .tflint.hcl
	cd infra/modules/platform_render && tflint --init && tflint --config .tflint.hcl
	$(UV_GATE) tool --from 'checkov==3.4.20' -- checkov -d infra

test: scripts-test

scripts-test:
	$(call ensure_tool,uv)
	$(UV_GATE) tool --from 'pytest==9.0.2' --with plumbum --with cyclopts --with pyyaml --with hypothesis --with "cmd-mox==0.2.0" -- pytest scripts/tests

check-fmt:
	$(MDTABLEFIX) --check $(MDTABLEFIX_SELECT) $(MDTABLEFIX_RULES)

INFRA_TEST_TARGETS := \
        doks-test \
        doks-policy \
        dev-cluster-test \
        cluster-provision-test \
        fluxcd-test \
        fluxcd-policy \
        vault-appliance-test \
        vault-appliance-policy \
        traefik-test \
        traefik-policy \
        external-dns-test \
        external-dns-policy \
        cert-manager-test \
        cert-manager-policy \
        vault-eso-test \
        vault-eso-policy \
        platform-render-test \
        cnpg-test \
        cnpg-policy \
        valkey-test \
        valkey-policy

.PHONY: $(INFRA_TEST_TARGETS)

$(INFRA_TEST_TARGETS): check-test-deps

check-test-deps:
	./scripts/check_test_dependencies.py

markdownlint: spelling
	$(call exec_or_bunx,markdownlint-cli2,'**/*.md',markdownlint-cli2@$(MARKDOWNLINT_CLI2_VERSION))

spelling:
	@$(TYPOS_CONFIG_BUILDER) gate --repository .

nixie:
	nixie --renderer merman

yamllint:
	$(UV_GATE) script -- scripts/lint_helm_manifests.py --kube-version $(KUBE_VERSION)

conftest:
	$(call ensure_tool,conftest)

tofu:
	$(call ensure_tool,tofu)

doks-test:
	tofu fmt -check infra/modules/doks
	tofu -chdir=infra/modules/doks/examples/basic init
	tofu -chdir=infra/modules/doks/examples/basic validate
	command -v tflint >/dev/null
	cd infra/modules/doks && tflint --init && tflint --config .tflint.hcl --version && tflint --config .tflint.hcl
	conftest test infra/modules/doks --policy infra/modules/doks/policy --ignore ".terraform"
	cd infra/modules/doks/tests && $(GO_TEST_ENV) DOKS_KUBERNETES_VERSION=$(DOKS_KUBERNETES_VERSION) go test -v
	# Optional: surface "changes pending" in logs without failing CI
	tofu -chdir=infra/modules/doks/examples/basic plan -detailed-exitcode \
	-var cluster_name=test \
	-var region=nyc1 \
	-var kubernetes_version=$(DOKS_KUBERNETES_VERSION) \
	-var 'node_pools=[{"name"="default","size"="s-2vcpu-2gb","node_count"=2,"auto_scale"=false,"min_nodes"=2,"max_nodes"=2}]' \
	|| test $$? -eq 2
	$(MAKE) doks-policy

doks-policy: conftest tofu
	tofu -chdir=infra/modules/doks/examples/basic plan -out=tfplan.binary -detailed-exitcode \
	-var cluster_name=test \
	-var region=nyc1 \
	-var kubernetes_version=$(DOKS_KUBERNETES_VERSION) \
	-var 'node_pools=[{"name"="default","size"="s-2vcpu-2gb","node_count"=2,"auto_scale"=false,"min_nodes"=2,"max_nodes"=2}]' \
	|| test $$? -eq 2
	tofu -chdir=infra/modules/doks/examples/basic show -json tfplan.binary > infra/modules/doks/examples/basic/plan.json
	conftest test infra/modules/doks/examples/basic/plan.json --policy infra/modules/doks/policy

dev-cluster-test: conftest tofu
	DOKS_KUBERNETES_VERSION=$(DOKS_KUBERNETES_VERSION) ./scripts/dev-cluster-test.sh

cluster-provision-test:
	@echo "Running nile-valley-infra-k8s cluster tests..."
	cd infra/clusters/nile-valley-infra-k8s/tests && $(GO_TEST_ENV) go test -v -timeout 30m ./...

fluxcd-test:
	tofu fmt -check infra/modules/fluxcd
	tofu -chdir=infra/modules/fluxcd/examples/basic init
	$(UV_GATE) script -- scripts/tofu_example_gate.py --module fluxcd
	command -v tflint >/dev/null
	cd infra/modules/fluxcd && tflint --init && tflint --config .tflint.hcl --version && tflint --config .tflint.hcl
	cd infra/modules/fluxcd/tests && $(GO_TEST_ENV) KUBECONFIG="$(FLUX_KUBECONFIG_PATH)" go test -v
	$(MAKE) fluxcd-policy

# The plan, its JSON export and the Conftest run happen inside one script so
# that a failure in any step reaches Make.
fluxcd-policy: conftest tofu
	$(UV_GATE) script -- scripts/tofu_plan_policy.py --module fluxcd

vault-appliance-test:
	tofu fmt -check infra/modules/vault_appliance
	tofu -chdir=infra/modules/vault_appliance/examples/basic init
	tofu -chdir=infra/modules/vault_appliance/examples/basic validate
	command -v tflint >/dev/null
	cd infra/modules/vault_appliance && tflint --init && tflint --config .tflint.hcl --version && tflint --config .tflint.hcl
	conftest test infra/modules/vault_appliance --policy infra/modules/vault_appliance/policy --ignore ".terraform"
	cd infra/modules/vault_appliance/tests && $(GO_TEST_ENV) go test -v
	DIGITALOCEAN_TOKEN=dummy tofu -chdir=infra/modules/vault_appliance/examples/basic plan -detailed-exitcode \
	-var name=vault-ci \
	-var region=nyc1 \
	-var 'allowed_ssh_cidrs=["203.0.113.10/32"]' \
	-var certificate_common_name=vault-ci.example.test \
	-var 'certificate_dns_names=["vault-ci.example.test"]' \
	-var recovery_shares=5 \
	-var recovery_threshold=3 \
	|| test $$? -eq 2
	$(MAKE) vault-appliance-policy

vault-appliance-policy: conftest tofu
	DIGITALOCEAN_TOKEN=dummy tofu -chdir=infra/modules/vault_appliance/examples/basic plan -out=tfplan.binary -detailed-exitcode \
	-var name=vault-ci \
	-var region=nyc1 \
	-var 'allowed_ssh_cidrs=["203.0.113.10/32"]' \
	-var certificate_common_name=vault-ci.example.test \
	-var 'certificate_dns_names=["vault-ci.example.test"]' \
	-var recovery_shares=5 \
	-var recovery_threshold=3 \
	|| test $$? -eq 2
	DIGITALOCEAN_TOKEN=dummy tofu -chdir=infra/modules/vault_appliance/examples/basic show -json tfplan.binary > infra/modules/vault_appliance/examples/basic/plan.json
	conftest test infra/modules/vault_appliance/examples/basic/plan.json --policy infra/modules/vault_appliance/policy
	rm -f infra/modules/vault_appliance/examples/basic/tfplan.binary infra/modules/vault_appliance/examples/basic/plan.json

traefik-test:
	# `TRAEFIK_KUBECONFIG_PATH` enables apply-mode validation/plan checks for the
	# basic example. When it is set, the ACME email and Cloudflare secret name
	# must also be set so failures are explicit (rather than surfacing later as
	# OpenTofu variable validation errors).
	tofu fmt -check infra/modules/traefik
	tofu -chdir=infra/modules/traefik/examples/render init
	tofu -chdir=infra/modules/traefik/examples/render validate
	TF_IN_AUTOMATION=1 tofu -chdir=infra/modules/traefik/examples/render plan -input=false -no-color -detailed-exitcode \
	|| test $$? -eq 2
	tofu -chdir=infra/modules/traefik/examples/basic init
	$(UV_GATE) script -- scripts/tofu_example_gate.py --module traefik
	command -v tflint >/dev/null
	cd infra/modules/traefik && tflint --init && tflint --config .tflint.hcl --version && tflint --config .tflint.hcl
	cd infra/modules/traefik/tests && $(GO_TEST_ENV) KUBECONFIG="$(TRAEFIK_KUBECONFIG_PATH)" go test -v
	$(MAKE) traefik-policy

traefik-policy: conftest tofu
	./scripts/traefik-render-policy.sh
	$(UV_GATE) script -- scripts/tofu_plan_policy.py --module traefik

# `traefik-e2e.sh` refuses to run without the same variables, so the recipe
# does not duplicate the check.
traefik-e2e: tofu
	./scripts/traefik-e2e.sh

external-dns-test:
	tofu fmt -check infra/modules/external_dns
	tofu -chdir=infra/modules/external_dns/examples/render init
	tofu -chdir=infra/modules/external_dns/examples/render validate
	TF_IN_AUTOMATION=1 tofu -chdir=infra/modules/external_dns/examples/render plan -input=false -no-color -detailed-exitcode \
	|| test $$? -eq 2
	tofu -chdir=infra/modules/external_dns/examples/basic init
	$(UV_GATE) script -- scripts/tofu_example_gate.py --module external-dns
	command -v tflint >/dev/null
	cd infra/modules/external_dns && tflint --init && tflint --config .tflint.hcl --version && tflint --config .tflint.hcl
	cd infra/modules/external_dns/tests && $(GO_TEST_ENV) KUBECONFIG="$(EXTERNAL_DNS_KUBECONFIG_PATH)" go test -v
	$(MAKE) external-dns-policy

external-dns-policy: conftest tofu
	./scripts/external-dns-render-policy.sh
	$(UV_GATE) script -- scripts/tofu_plan_policy.py --module external-dns

cert-manager-test:
	tofu fmt -check infra/modules/cert_manager
	tofu -chdir=infra/modules/cert_manager/examples/render init
	tofu -chdir=infra/modules/cert_manager/examples/render validate
	TF_IN_AUTOMATION=1 tofu -chdir=infra/modules/cert_manager/examples/render plan -input=false -no-color -detailed-exitcode \
	|| test $$? -eq 2
	tofu -chdir=infra/modules/cert_manager/examples/basic init
	$(UV_GATE) script -- scripts/tofu_example_gate.py --module cert-manager
	command -v tflint >/dev/null
	cd infra/modules/cert_manager && tflint --init && tflint --config .tflint.hcl --version && tflint --config .tflint.hcl
	cd infra/modules/cert_manager/tests && $(GO_TEST_ENV) KUBECONFIG="$(CERT_MANAGER_KUBECONFIG_PATH)" go test -v
	$(MAKE) cert-manager-policy

cert-manager-policy: conftest tofu
	./scripts/cert-manager-render-policy.sh
	$(UV_GATE) script -- scripts/tofu_plan_policy.py --module cert-manager

vault-eso-test:
	tofu fmt -check infra/modules/vault_eso
	tofu -chdir=infra/modules/vault_eso/examples/render init
	tofu -chdir=infra/modules/vault_eso/examples/render validate
	TF_IN_AUTOMATION=1 tofu -chdir=infra/modules/vault_eso/examples/render plan -input=false -no-color -detailed-exitcode \
	|| test $$? -eq 2
	tofu -chdir=infra/modules/vault_eso/examples/basic init
	$(UV_GATE) script -- scripts/tofu_example_gate.py --module vault-eso
	command -v tflint >/dev/null
	cd infra/modules/vault_eso && tflint --init && tflint --config .tflint.hcl --version && tflint --config .tflint.hcl
	cd infra/modules/vault_eso/tests && $(GO_TEST_ENV) KUBECONFIG="$(VAULT_ESO_KUBECONFIG_PATH)" go test -v
	$(MAKE) vault-eso-policy

vault-eso-policy: conftest tofu
	./scripts/vault-eso-render-policy.sh
	$(UV_GATE) script -- scripts/tofu_plan_policy.py --module vault-eso

.PHONY: cnpg-test
cnpg-test: ## Run CNPG module Terratest suite
	@echo "Running CNPG module tests..."
	cd infra/modules/cnpg/tests && go test -v -timeout 30m ./...

.PHONY: cnpg-policy
cnpg-policy: ## Run CNPG render policy checks
	@echo "Running CNPG render policy checks..."
	./scripts/cnpg-render-policy.sh

.PHONY: valkey-test
valkey-test: ## Run Valkey module Terratest suite
	@echo "Running Valkey module tests..."
	cd infra/modules/valkey/tests && $(GO_TEST_ENV) go test -v -timeout 30m ./...

.PHONY: valkey-policy
valkey-policy: ## Run Valkey render policy checks
	@echo "Running Valkey render policy checks..."
	./scripts/valkey-render-policy.sh

.PHONY: platform-render-test
platform-render-test: ## Run platform_render module Terratest suite
	@echo "Running platform_render module tests..."
	cd infra/modules/platform_render/tests && $(GO_TEST_ENV) go test -v -timeout 30m ./...

YAMLLINT ?= yamllint
ACTIONLINT ?= actionlint

# Every tracked YAML file; the `yamllint` target above checks rendered Helm
# manifests. `.yamllint.yml` resolves its base against the working directory.
.PHONY: yamllint-tracked actionlint
yamllint-tracked:
	set -euo pipefail; git ls-files -z '*.yml' '*.yaml' | xargs -0 -r $(YAMLLINT) --strict --

actionlint:
	$(ACTIONLINT)
