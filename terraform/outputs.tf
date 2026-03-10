###############################################################################
# LexGuard – Terraform Outputs
###############################################################################

output "namespace" {
  description = "Kubernetes namespace where LexGuard is deployed"
  value       = kubernetes_namespace.lexguard.metadata[0].name
}

output "gke_cluster_name" {
  description = "GKE cluster name (cloud mode only)"
  value       = var.deployment_mode == "cloud" ? google_container_cluster.lexguard[0].name : "n/a (local mode)"
}

output "gke_cluster_endpoint" {
  description = "GKE cluster endpoint (cloud mode only)"
  value       = var.deployment_mode == "cloud" ? google_container_cluster.lexguard[0].endpoint : "n/a"
  sensitive   = true
}

output "monitoring_namespace" {
  description = "Namespace where Prometheus/Grafana are deployed"
  value       = "monitoring"
}
