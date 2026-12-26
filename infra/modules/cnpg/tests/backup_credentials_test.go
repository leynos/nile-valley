package tests

import (
	"testing"

	"github.com/gruntwork-io/terratest/modules/terraform"
	"github.com/stretchr/testify/require"
)

func TestRenderRejectsInlineBackupCredentials(t *testing.T) {
	for _, field := range []string{"backup_s3_access_key_id", "backup_s3_secret_access_key"} {
		t.Run(field, func(t *testing.T) {
			vars := renderVarsWithBackup(t)
			vars[field] = "example"
			_, opts := setupRender(t, vars)
			_, err := terraform.InitAndPlanE(t, opts)
			require.ErrorContains(t, err, "Render mode forbids inline")
		})
	}
}
