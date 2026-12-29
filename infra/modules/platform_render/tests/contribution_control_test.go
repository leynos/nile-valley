package tests

import (
	"crypto/rand"
	"encoding/json"
	"os"
	"os/exec"
	"slices"
	"strings"
	"testing"

	"github.com/stretchr/testify/require"
)

// runFailure keeps child assertion diagnostics private even on regression.
func runFailure(t *testing.T, name, marker, diagnostic string) {
	t.Helper()
	cmd := exec.CommandContext(t.Context(), os.Args[0], "-test.run=^"+name+"$")
	cmd.Env = append(os.Environ(), "NILE_CONTROL="+marker)
	raw, err := cmd.CombinedOutput()
	require.Error(t, err, "mutation was accepted")
	require.False(t, strings.Contains(string(raw), marker), "sensitive assertion exposed payload")
	require.True(t, strings.Contains(string(raw), diagnostic), "wrong failure path")
}

func TestSensitiveReferenceFailure(t *testing.T) {
	if marker := os.Getenv("NILE_CONTROL"); marker != "" {
		checkReferences(t, "kind: "+marker+"\n", "unused")
		return
	}
	runFailure(t, t.Name(), rand.Text(), "invalid ExternalSecret kind")
}

func TestStrayDisabledPath(t *testing.T) {
	if os.Getenv("NILE_CONTROL") == "" {
		runFailure(t, t.Name(), rand.Text(), "unexpected manifest inventory")
		return
	}
	vars := map[string]any{"traefik_enabled": true}
	counts := moduleCounts{"traefik": len(expectedPaths["traefik"]), "cnpg": 0, "external_dns": 0, "vault_eso": 0, "cert_manager": 0}
	manifests := map[string]string{}
	for _, path := range expectedPaths["traefik"] {
		manifests[path] = "ok"
	}
	delete(manifests, "platform/traefik/namespace.yaml")
	manifests["platform/databases/namespace-databases.yaml"] = "stray"
	outputs := map[string]output{}
	for key, v := range map[string]any{"manifest_counts_by_module": counts, "manifest_count": len(manifests), "enabled_modules": []string{"traefik"}, "rendered_manifests": manifests} {
		data, err := json.Marshal(v)
		require.NoError(t, err)
		outputs[key] = output{Value: data}
	}
	assertContributions(t, vars, outputs)
}

// expectedPaths is the reviewed default inventory. CNPG only adds its
// ExternalSecrets when both CNPG and the Vault integration are enabled.
var expectedPaths = map[string][]string{
	"cert_manager": {
		"platform/cert-manager/cluster-issuer-acme-production.yaml",
		"platform/cert-manager/cluster-issuer-acme-staging.yaml",
		"platform/cert-manager/helmrelease.yaml",
		"platform/cert-manager/kustomization.yaml",
		"platform/cert-manager/namespace.yaml",
		"platform/cert-manager/pdb-cert-manager-cainjector.yaml",
		"platform/cert-manager/pdb-cert-manager-webhook.yaml",
		"platform/sources/cert-manager-repo.yaml",
	},
	"cnpg": {
		"platform/databases/cnpg-operator-helmrelease.yaml",
		"platform/databases/kustomization.yaml",
		"platform/databases/namespace-cnpg-system.yaml",
		"platform/databases/namespace-databases.yaml",
		"platform/databases/nile-valley-pg-cluster.yaml",
		"platform/databases/pdb-cnpg-cluster.yaml",
		"platform/sources/cloudnative-pg-repo.yaml",
	},
	"external_dns": {
		"platform/external-dns/helmrelease.yaml",
		"platform/external-dns/kustomization.yaml",
		"platform/external-dns/namespace.yaml",
		"platform/sources/external-dns-repo.yaml",
	},
	"traefik": {
		"platform/sources/traefik-repo.yaml",
		"platform/traefik/cluster-issuer.yaml",
		"platform/traefik/crds/traefik-crds.yaml",
		"platform/traefik/helmrelease.yaml",
		"platform/traefik/kustomization.yaml",
		"platform/traefik/namespace.yaml",
	},
	"vault_eso": {
		"platform/sources/external-secrets-repo.yaml",
		"platform/vault/approle-auth-secret.yaml",
		"platform/vault/cluster-secret-store-kv.yaml",
		"platform/vault/helmrelease.yaml",
		"platform/vault/kustomization.yaml",
		"platform/vault/namespace.yaml",
		"platform/vault/pdb-external-secrets-webhook.yaml",
	},
}

// assertInventory checks every member, including shared repository paths.
// Never include actual paths or payloads in failure output.
func assertInventory(t *testing.T, vars map[string]any, manifests map[string]string, counts moduleCounts) {
	t.Helper()
	for module, base := range expectedPaths {
		if vars[module+"_enabled"] != true {
			continue
		}
		paths := base
		if module == "cnpg" && vars["vault_eso_enabled"] == true {
			paths = append(slices.Clone(base), "platform/databases/external-secret-app.yaml", "platform/databases/external-secret-superuser.yaml")
		}
		require.True(t, len(paths) == counts[module], "unexpected manifest inventory for %s", module)
		for _, path := range paths {
			require.True(t, strings.TrimSpace(manifests[path]) != "", "unexpected manifest inventory for %s", module)
		}
	}
}

func TestWrapperFeatureDefaults(t *testing.T) {
	vars := testVars()
	for name := range modulePaths {
		delete(vars, name+"_enabled")
	}
	delete(vars, "valkey_enabled")
	outputs := setup(t, vars).outputs(t)
	assertContributions(t, testVars(), outputs)
}
