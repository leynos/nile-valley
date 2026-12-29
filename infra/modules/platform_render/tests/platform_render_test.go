package tests

import (
	"bytes"
	"encoding/json"
	"slices"
	"strings"
	"testing"

	"github.com/stretchr/testify/require"
	"go.yaml.in/yaml/v3"
)

var modulePaths = map[string]string{
	"traefik":      "platform/traefik/helmrelease.yaml",
	"external_dns": "platform/external-dns/helmrelease.yaml",
	"cert_manager": "platform/cert-manager/helmrelease.yaml",
	"vault_eso":    "platform/vault/helmrelease.yaml",
	"cnpg":         "platform/databases/nile-valley-pg-cluster.yaml",
}

func TestPlatformRenderModuleValidate(t *testing.T) {
	setup(t, testVars()).run(t, "validate", "-no-color")
}

// assertContributions requires exact flag coverage, real paths, and agreement
// between map size and counts even when only one module is enabled.
func assertContributions(t *testing.T, vars map[string]any, outputs map[string]output) {
	t.Helper()
	manifests := value[map[string]string](t, outputs, "rendered_manifests")
	counts := value[moduleCounts](t, outputs, "manifest_counts_by_module")
	total := value[int](t, outputs, "manifest_count")
	var enabled []string
	require.True(t, countsMatch(counts, total), "invalid module counts")
	for mod, key := range modulePaths {
		count := counts[mod]
		_, present := manifests[key]
		if vars[mod+"_enabled"] == true {
			enabled = append(enabled, mod)
			require.True(t, present, "missing manifest for %s", mod)
			require.Positive(t, count)
		} else {
			require.False(t, present, "unexpected manifest for %s", mod)
			require.Zero(t, count)
		}
	}
	require.ElementsMatch(t, enabled, value[[]string](t, outputs, "enabled_modules"))
	require.True(t, len(manifests) == total, "incorrect manifest total")
	assertInventory(t, vars, manifests, counts)
}

func TestPlatformRenderModuleRendersManifests(t *testing.T) {
	vars := testVars()
	w := setup(t, vars)
	outputs := w.outputs(t)
	assertContributions(t, vars, outputs)
	manifests := value[map[string]string](t, outputs, "rendered_manifests")
	require.NotEmpty(t, w.canary)
	require.True(t, strings.Contains(manifests["platform/vault/approle-auth-secret.yaml"], w.canary), "missing generated canary")
	for _, role := range []string{"superuser", "app"} {
		checkReferences(t, manifests["platform/databases/external-secret-"+role+".yaml"], vars["cnpg_"+role+"_vault_path"])
	}
}

// checkReferences proves both fields use the intended path and property.
func checkReferences(t *testing.T, manifest string, path any) {
	t.Helper()
	var secret struct {
		Kind string
		Spec struct {
			Data []struct {
				SecretKey string                         `yaml:"secretKey"`
				RemoteRef struct{ Key, Property string } `yaml:"remoteRef"`
			}
		}
	}
	require.True(t, yaml.Unmarshal([]byte(manifest), &secret) == nil, "invalid ExternalSecret YAML")
	require.True(t, secret.Kind == "ExternalSecret", "invalid ExternalSecret kind")
	var keys []string
	for _, field := range secret.Spec.Data {
		require.True(t, field.RemoteRef.Key == path, "unexpected Vault path")
		require.True(t, field.SecretKey == field.RemoteRef.Property, "invalid ExternalSecret property")
		keys = append(keys, field.SecretKey)
	}
	slices.Sort(keys)
	require.True(t, slices.Equal(keys, []string{"password", "username"}), "invalid ExternalSecret keys")
}

func TestPlatformRenderModuleFeatureFlagsDisableModules(t *testing.T) {
	vars := testVars()
	for mod := range modulePaths {
		vars[mod+"_enabled"] = mod == "traefik"
	}
	assertContributions(t, vars, setup(t, vars).outputs(t))
}

func TestPlatformRenderModuleVaultOptionalWhenEsoDisabled(t *testing.T) {
	vars := testVars()
	vars["vault_eso_enabled"] = false
	for _, key := range []string{"vault_address", "vault_ca_bundle_pem", "vault_approle_role_id", "vault_approle_secret_id"} {
		vars[key] = nil
	}
	vars["cnpg_superuser_vault_path"] = ""
	vars["cnpg_app_vault_path"] = ""
	outputs := setup(t, vars).outputs(t)
	assertContributions(t, vars, outputs)
	for key := range value[map[string]string](t, outputs, "rendered_manifests") {
		require.False(t, strings.HasPrefix(key, "platform/databases/external-secret-"), "unexpected CNPG ExternalSecret")
	}
}

func TestPlatformRenderModuleOutputsTraefikIngressClassName(t *testing.T) {
	require.Equal(t, "traefik", value[string](t, setup(t, testVars()).outputs(t), "traefik_ingress_class_name"))
}

func TestPlatformRenderModuleOutputsCNPGEndpoint(t *testing.T) {
	require.Equal(t, "nile-valley-pg-main-rw.databases.svc.cluster.local", value[string](t, setup(t, testVars()).outputs(t), "cnpg_primary_endpoint"))
}

func TestPlatformRenderModuleInputValidation(t *testing.T) {
	for _, tc := range []struct {
		name, key string
		bad       any
		detail    string
	}{
		{"BlankClusterName", "cluster_name", "   ", "cluster_name must not be blank"},
		{"InvalidClusterNameChars", "cluster_name", "Invalid_Cluster_Name", "cluster_name must contain only lowercase letters, numbers, and hyphens"},
		{"InvalidDomain", "domain", "not-a-domain", "domain must be a valid DNS domain name"},
		{"InvalidEmail", "acme_email", "not-an-email", "acme_email must be a valid email address"},
		{"BlankCloudflareSecretName", "cloudflare_api_token_secret_name", "", "cloudflare_api_token_secret_name must be a valid Kubernetes Secret name"},
		{"InvalidVaultAddress", "vault_address", "http://vault.example.test", "vault_address must be an HTTPS URL"},
		{"ValkeyEnabledNotAllowed", "valkey_enabled", true, "Valkey is not currently supported due to provider version incompatibility"},
		{"BlankSuperuserPath", "cnpg_superuser_vault_path", "", "cnpg_superuser_vault_path must be set when cnpg_enabled and vault_eso_enabled are true"},
		{"BlankApplicationPath", "cnpg_app_vault_path", "", "cnpg_app_vault_path must be set when cnpg_enabled and vault_eso_enabled are true"},
	} {
		t.Run(tc.name, func(t *testing.T) {
			vars := testVars()
			vars[tc.key] = tc.bad
			w := setup(t, vars)
			raw, err := w.tofu(t, "plan", "-input=false", "-json")
			require.Error(t, err)
			require.True(t, hasValidationError(raw, tc.detail), "expected module validation for %s", tc.key)
		})
	}
}

// hasValidationError checks OpenTofu's structured diagnostic, not argv echoes.
func hasValidationError(raw []byte, detail string) bool {
	for _, line := range bytes.Split(raw, []byte("\n")) {
		var event struct {
			Diagnostic struct {
				Severity, Summary, Detail string
				Range                     struct{ Filename string }
			}
		}
		if json.Unmarshal(line, &event) != nil {
			continue
		}
		d := event.Diagnostic
		if d.Severity != "error" || d.Summary != "Invalid value for variable" {
			continue
		}
		if d.Range.Filename == "main.tf" && strings.HasPrefix(d.Detail, detail) {
			return true
		}
	}
	return false
}

func TestPlatformRenderModuleManifestPathsContainExpectedKeys(t *testing.T) {
	outputs := setup(t, testVars()).outputs(t)
	manifests := value[map[string]string](t, outputs, "rendered_manifests")
	for module, path := range modulePaths {
		require.True(t, strings.TrimSpace(manifests[path]) != "", "missing or empty contribution from %s", module)
	}
}

func TestPlatformRenderModuleManifestCountMatchesSum(t *testing.T) {
	outputs := setup(t, testVars()).outputs(t)
	counts := value[moduleCounts](t, outputs, "manifest_counts_by_module")
	total := value[int](t, outputs, "manifest_count")
	require.True(t, countsMatch(counts, total))
	counts["cnpg"]++
	require.False(t, countsMatch(counts, total), "modified count must invalidate the total")
	counts["cnpg"]--
	require.True(t, countsMatch(counts, total), "restored count must match")
}

// countsMatch checks that every expected module contributed a non-negative
// integer, including a zero for each module disabled by its feature switch.
func countsMatch(counts map[string]int, total int) bool {
	if len(counts) != len(modulePaths) || total <= 0 {
		return false
	}
	for module := range modulePaths {
		count, ok := counts[module]
		if !ok {
			return false
		}
		if count < 0 || count > total {
			return false
		}
		total -= count
	}
	return total == 0
}
