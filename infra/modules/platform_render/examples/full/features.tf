# Preserve the full example defaults when testing individual switches.
variable "traefik_enabled" {
  type     = bool
  default  = true
  nullable = false
}

variable "cert_manager_enabled" {
  type     = bool
  default  = true
  nullable = false
}

variable "external_dns_enabled" {
  type     = bool
  default  = true
  nullable = false
}

variable "vault_eso_enabled" {
  type     = bool
  default  = true
  nullable = false
}

variable "cnpg_enabled" {
  type     = bool
  default  = true
  nullable = false
}

variable "valkey_enabled" {
  type     = bool
  default  = false
  nullable = false
}

variable "cnpg_superuser_vault_path" {
  description = "Example Vault reference for the CNPG superuser credentials"
  type        = string
  default     = "secret/data/example/superuser"
}

variable "cnpg_app_vault_path" {
  description = "Example Vault reference for the CNPG app credentials"
  type        = string
  default     = "secret/data/example/app"
}
