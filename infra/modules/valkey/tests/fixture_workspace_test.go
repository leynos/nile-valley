package tests

import (
	"bytes"
	"os"
	"os/exec"
	"path/filepath"
	"testing"
)

// Exercise the apply workspace without initializing providers or contacting a cluster.
func TestValkeyFixtureWorkspace(t *testing.T) {
	if _, err := exec.LookPath("tofu"); err != nil {
		t.Fatal(err)
	}
	example, opts := setupApply(t, baseApplyVars())
	if example != opts.TerraformDir {
		t.Fatal("apply must use the staged example")
	}
	const bundle = "fixtures/platform/shared-fixtures.json"
	original, err := os.ReadFile(filepath.Join("../../../..", bundle))
	if err != nil {
		t.Fatal(err)
	}
	module := filepath.Clean(filepath.Join(example, "../.."))
	root := filepath.Clean(filepath.Join(module, "../../.."))
	if example != filepath.Join(root, "infra/modules/valkey/examples/basic") {
		t.Fatal("expected staged infra/modules/valkey layout")
	}
	if _, err := os.Stat(filepath.Join(module, "fixture.tf")); err != nil {
		t.Fatal(err)
	}
	staged, err := os.ReadFile(filepath.Join(root, bundle))
	if err != nil {
		t.Fatal(err)
	}
	if !bytes.Equal(staged, original) {
		t.Fatal("staged fixture differs from the checked-in bundle")
	}
}
