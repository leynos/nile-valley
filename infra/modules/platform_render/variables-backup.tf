variable "cnpg_backup_enabled" {
  description = "Enable S3-compatible backups for CNPG"
  type        = bool
  default     = false
  nullable    = false
}

variable "cnpg_backup_destination_path" {
  description = "Deprecated. Inline credentials are rejected in render mode."
  type        = string
  default     = ""
}

variable "cnpg_backup_endpoint_url" {
  description = "S3-compatible endpoint URL for CNPG backups (required when cnpg_backup_enabled is true)"
  type        = string
  default     = ""
}

variable "cnpg_backup_s3_access_key_id" {
  description = "Deprecated. Inline credentials are rejected in render mode."
  type        = string
  default     = ""
  sensitive   = true
}

variable "cnpg_backup_s3_secret_access_key" {
  description = "Deprecated. Inline credentials are rejected in render mode."
  type        = string
  default     = ""
  sensitive   = true
}
variable "cnpg_backup_secret_name" {
  description = "Existing Secret in the database namespace containing ACCESS_KEY_ID and SECRET_ACCESS_KEY"
  type        = string
  default     = ""
}
