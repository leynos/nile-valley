package tests

import (
	"encoding/json"
	"fmt"
	"os/exec"
	"path/filepath"
	"testing"

	"github.com/stretchr/testify/require"
)

const namespace = "platform_render.policy.outputs"

// checkPolicy passes only the two inputs covered by the existing rule.
// A matching exit code alone could also signal a broken policy loader.
func (w workspace) checkPolicy(t *testing.T, counts map[string]int, total int, wantDenial string) {
	t.Helper()
	w.write(t, "counts.json", map[string]any{
		"manifest_counts_by_module": map[string]any{"value": counts},
		"manifest_count":            map[string]any{"value": total},
	})
	policy := filepath.Join(w.dir, "..", "..", "policy", "outputs")
	cmd := exec.CommandContext(t.Context(), "conftest", "test", "counts.json", "--policy", policy, "--namespace", namespace, "--output", "json")
	cmd.Env = w.env
	cmd.Dir = w.dir
	raw, err := cmd.Output()
	var results []struct {
		Namespace string
		Successes int
		Failures  []struct{ Msg string }
	}
	require.NoError(t, json.Unmarshal(raw, &results), "conftest did not return JSON")
	require.Len(t, results, 1)
	result := results[0]
	require.Equal(t, namespace, result.Namespace)
	if wantDenial == "" {
		require.NoError(t, err)
		require.Positive(t, result.Successes)
		require.Empty(t, result.Failures)
		return
	}
	var exit *exec.ExitError
	require.ErrorAs(t, err, &exit)
	require.Equal(t, 1, exit.ExitCode())
	require.Len(t, result.Failures, 1)
	require.Equal(t, wantDenial, result.Failures[0].Msg)
}

func TestPlatformRenderModuleOutputPolicy(t *testing.T) {
	_, err := exec.LookPath("conftest")
	require.NoError(t, err, "conftest is required")
	w := setup(t, testVars())
	outputs := w.outputs(t)
	counts := value[moduleCounts](t, outputs, "manifest_counts_by_module")
	total := value[int](t, outputs, "manifest_count")
	w.checkPolicy(t, counts, total, "")
	w.checkPolicy(t, counts, total+1, fmt.Sprintf("manifest_count %d does not equal sum %d", total+1, total))

	// A set comprehension would silently discard one of the repeated counts.
	duplicates := map[string]int{"cnpg": 2, "traefik": 2}
	w.checkPolicy(t, duplicates, 4, "")
	w.checkPolicy(t, duplicates, 2, "manifest_count 2 does not equal sum 4")
}
