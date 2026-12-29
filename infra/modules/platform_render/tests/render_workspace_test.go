package tests

import (
	"bytes"
	"crypto/rand"
	"encoding/json"
	"errors"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"testing"

	"github.com/stretchr/testify/require"
	testutil "nile-valley/infra/testutil"
)

// workspace confines provider state, generated inputs and sensitive outputs
// to one invocation. For example, each negative plan gets a fresh copy.
type workspace struct {
	dir    string
	canary string
	env    []string
}

// testVars supplies a synthetic, per-run AppRole ID and independent CNPG paths.
func testVars() map[string]any {
	return map[string]any{
		"cluster_name":                     "preview-test",
		"domain":                           "example.test",
		"acme_email":                       "admin@example.test",
		"cloudflare_api_token_secret_name": "cloudflare-api-token",
		"vault_address":                    "https://vault.example.test:8200",
		"vault_approle_role_id":            rand.Text(),
		"vault_approle_secret_id":          rand.Text(),
		"cnpg_superuser_vault_path":        "secret/data/preview/administrator",
		"cnpg_app_vault_path":              "secret/data/preview/application",
		"traefik_enabled":                  true,
		"cert_manager_enabled":             true,
		"external_dns_enabled":             true,
		"vault_eso_enabled":                true,
		"cnpg_enabled":                     true,
		"valkey_enabled":                   false,
	}
}

const fullExample = "infra/modules/platform_render/examples/full"

// setup copies the full example and sibling modules, then verifies init
// separately so a provider failure cannot satisfy a validation case.
func setup(t *testing.T, vars map[string]any) workspace {
	t.Helper()
	_, err := exec.LookPath("tofu")
	require.NoError(t, err, "OpenTofu is required")
	// Register before SetupFixtureTerraform creates its t.TempDir. Go runs cleanups in reverse order.
	var example string
	t.Cleanup(func() {
		if example != "" {
			assertWorkspaceRemoved(t, example)
		}
	})
	dir, opts := testutil.SetupFixtureTerraform(t, testutil.TerraformConfig{
		SourceRootRel: "..",
		TfSubDir:      "examples/full",
	})
	example = dir
	require.NoError(t, os.Chmod(dir, 0700))
	secret, _ := vars["vault_approle_secret_id"].(string)
	w := workspace{dir: dir, canary: secret, env: testutil.TerraformEnv(t, opts.EnvVars)}
	w.write(t, "render.auto.tfvars.json", vars)
	w.run(t, "init", "-backend=false", "-input=false", "-no-color")
	return w
}

// write stores JSON in the private tree, e.g. for conftest or nullable inputs.
func (w workspace) write(t *testing.T, name string, value any) {
	t.Helper()
	raw, err := json.Marshal(value)
	require.NoError(t, err)
	require.NoError(t, os.WriteFile(filepath.Join(w.dir, name), raw, 0600))
}

// tofu keeps machine output in memory. Terratest normally logs arguments and
// output, which would expose credentials even for a successful output command.
func (w workspace) tofu(t *testing.T, args ...string) ([]byte, error) {
	t.Helper()
	cmd := exec.CommandContext(t.Context(), "tofu", args...)
	cmd.Dir = w.dir
	cmd.Env = w.env
	var diagnostics bytes.Buffer
	cmd.Stderr = &diagnostics
	raw, err := cmd.Output()
	if w.canary != "" {
		require.False(t, bytes.Contains(diagnostics.Bytes(), []byte(w.canary)), "unexpected canary in stderr")
		if args[0] != "output" {
			require.False(t, bytes.Contains(raw, []byte(w.canary)), "unexpected canary in stdout")
		}
	}
	return raw, err
}

// run requires success and exposes only the operation name and exit status.
func (w workspace) run(t *testing.T, args ...string) []byte {
	t.Helper()
	raw, err := w.tofu(t, args...)
	if err != nil {
		t.Fatalf("%s failed: %v", args[0], err)
	}
	return raw
}

// output separates metadata from potentially sensitive JSON until checked.
type output struct {
	Sensitive bool            `json:"sensitive"`
	Value     json.RawMessage `json:"value"`
}

// outputs verifies sensitivity before a test can inspect any manifest.
func (w workspace) outputs(t *testing.T) map[string]output {
	t.Helper()
	w.run(t, "apply", "-input=false", "-auto-approve", "-no-color")
	var result map[string]output
	require.NoError(t, json.Unmarshal(w.run(t, "output", "-json"), &result))
	for _, key := range []string{"rendered_manifests", "manifest_count", "manifest_counts_by_module"} {
		require.True(t, result[key].Sensitive, "sensitivity missing for %s", key)
	}
	return result
}

// value reads a named output into its expected shape without logging payloads.
func value[T any](t *testing.T, outputs map[string]output, name string) T {
	t.Helper()
	var result T
	if json.Unmarshal(outputs[name].Value, &result) != nil {
		t.Fatalf("invalid or absent %s", name)
	}
	return result
}

// moduleCounts prevents the standard JSON decoder from silently converting a
// null contribution to zero and masking a missing disabled module count.
type moduleCounts map[string]int

// UnmarshalJSON requires whole counts, e.g. {"cnpg":3}, for each entry.
func (counts *moduleCounts) UnmarshalJSON(raw []byte) error {
	var values map[string]*int
	if err := json.Unmarshal(raw, &values); err != nil {
		return err
	}
	if len(values) == 0 {
		return errors.New("empty counts")
	}
	result := moduleCounts{}
	for module, count := range values {
		if count == nil || *count < 0 {
			return errors.New("invalid count")
		}
		result[module] = *count
	}
	*counts = result
	return nil
}

func TestRejectMalformedModuleCounts(t *testing.T) {
	for _, raw := range []string{`null`, `{}`, `{"cnpg":null}`, `{"cnpg":1.5}`, `{"cnpg":"2"}`, `{"cnpg":-1}`} {
		var counts moduleCounts
		require.Error(t, json.Unmarshal([]byte(raw), &counts))
	}
}

// assertWorkspaceRemoved observes cleanup without attempting a second removal.
func assertWorkspaceRemoved(t *testing.T, example string) {
	t.Helper()
	root, ok := strings.CutSuffix(example, string(filepath.Separator)+filepath.FromSlash(fullExample))
	require.True(t, ok, "unexpected render workspace layout")
	require.NotEmpty(t, root)
	_, err := os.Lstat(root)
	require.ErrorIs(t, err, os.ErrNotExist, "private render workspace was left behind")
}

func TestPartialWorkspaceRemoval(t *testing.T) {
	if os.Getenv("NILE_CONTROL") == "" {
		runFailure(t, t.Name(), rand.Text(), "private render workspace was left behind")
		return
	}
	root := t.TempDir()
	require.NoError(t, os.Mkdir(filepath.Join(root, "cnpg"), 0700))
	assertWorkspaceRemoved(t, filepath.Join(root, fullExample))
}
