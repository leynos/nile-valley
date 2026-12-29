package testutil

import (
	"os"
	"path/filepath"
	"testing"

	"github.com/gruntwork-io/terratest/modules/terraform"
)

// SetupFixtureTerraform stages a module example and its repository-relative
// fixture bundle under one private test root. Call from the module tests,
// e.g. with SourceRootRel ".." and TfSubDir "examples/render".
func SetupFixtureTerraform(t *testing.T, config TerraformConfig) (string, *terraform.Options) {
	t.Helper()
	module, err := filepath.Abs(config.SourceRootRel)
	if err != nil {
		t.Fatal(err)
	}
	// The orchestration module also loads sibling modules via ../ references.
	destination := filepath.Join("infra", "modules", filepath.Base(module))
	if filepath.Base(module) == "platform_render" {
		config.SourceRootRel = filepath.Join(config.SourceRootRel, "..")
		config.TfSubDir = filepath.Join("platform_render", config.TfSubDir)
		destination = filepath.Dir(destination)
	}
	subdir := config.TfSubDir
	config.TfSubDir = "."
	copied, opts := SetupTerraform(t, config)
	root := t.TempDir()
	target := filepath.Join(root, destination)
	if err := os.MkdirAll(filepath.Dir(target), 0700); err != nil {
		t.Fatal(err)
	}
	if err := os.Rename(copied, target); err != nil {
		t.Fatal(err)
	}
	const fixture = "fixtures/platform/shared-fixtures.json"
	data, err := os.ReadFile(filepath.Join(module, "../../..", fixture))
	if err != nil {
		t.Fatal(err)
	}
	out := filepath.Join(root, fixture)
	if err := os.MkdirAll(filepath.Dir(out), 0700); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(out, data, 0600); err != nil {
		t.Fatal(err)
	}
	opts.TerraformDir = filepath.Join(target, subdir)
	return opts.TerraformDir, opts
}
