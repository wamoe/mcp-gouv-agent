###############################################################################
# LexGuard – Terraform Variables
###############################################################################

variable "deployment_mode" {
  description = "Deployment target: 'local' (Minikube) or 'cloud' (GKE)"
  type        = string
  default     = "local"

  validation {
    condition     = contains(["local", "cloud"], var.deployment_mode)
    error_message = "deployment_mode must be 'local' or 'cloud'."
  }
}

# ── GCP (cloud mode) ──────────────────────────────────────────────────────────
variable "gcp_project_id" {
  description = "GCP project ID (required for cloud mode)"
  type        = string
  default     = ""
}

variable "gcp_region" {
  description = "GCP region for GKE cluster"
  type        = string
  default     = "europe-west1"
}

variable "gke_node_count" {
  description = "Initial number of GKE nodes per zone"
  type        = number
  default     = 3
}

variable "gke_machine_type" {
  description = "GKE node machine type"
  type        = string
  default     = "e2-standard-4"
}

# ── Secrets ────────────────────────────────────────────────────────────────────
variable "mongodb_root_username" {
  description = "MongoDB root username"
  type        = string
  default     = "lexguard"
  sensitive   = true
}

variable "mongodb_root_password" {
  description = "MongoDB root password"
  type        = string
  sensitive   = true
}

variable "elasticsearch_password" {
  description = "Elasticsearch built-in elastic user password"
  type        = string
  sensitive   = true
}

variable "grafana_admin_password" {
  description = "Grafana admin password"
  type        = string
  sensitive   = true
}
