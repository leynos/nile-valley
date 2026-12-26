# -----------------------------------------------------------------------------
# External Secrets Configuration (shared across modules)
# -----------------------------------------------------------------------------

variable "eso_cluster_secret_store_name" {
  description = "Name of the ClusterSecretStore for External Secrets Operator"
  type        = string
  default     = "vault-kv"

  validation {
    condition = (
      length(trimspace(var.eso_cluster_secret_store_name)) > 0 &&
      length(trimspace(var.eso_cluster_secret_store_name)) <= 63 &&
      can(regex(
        "^[a-z0-9]([-a-z0-9]*[a-z0-9])?$",
        trimspace(var.eso_cluster_secret_store_name)
      ))
    )
    error_message = "eso_cluster_secret_store_name must be a valid Kubernetes resource name of 63 characters or fewer"
  }
}

variable "cnpg_superuser_vault_path" {
  description = "Vault path for CNPG superuser credentials"
  type        = string
  default     = ""

  validation {
    condition = (
      !var.cnpg_enabled ||
      !var.vault_eso_enabled ||
      length(trimspace(var.cnpg_superuser_vault_path)) > 0
    )
    error_message = "cnpg_superuser_vault_path must be set when cnpg_enabled and vault_eso_enabled are true"
  }
}

variable "cnpg_app_vault_path" {
  description = "Vault path for CNPG application credentials"
  type        = string
  default     = ""

  validation {
    condition = (
      !var.cnpg_enabled ||
      !var.vault_eso_enabled ||
      length(trimspace(var.cnpg_app_vault_path)) > 0
    )
    error_message = "cnpg_app_vault_path must be set when cnpg_enabled and vault_eso_enabled are true"
  }
}
