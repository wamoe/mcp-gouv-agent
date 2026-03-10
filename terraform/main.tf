###############################################################################
# LexGuard – Terraform Infrastructure
# Supports two modes:
#   local  → Minikube (no cloud credentials needed)
#   cloud  → Google Kubernetes Engine (GKE)
###############################################################################

terraform {
  required_version = ">= 1.6.0"

  required_providers {
    kubernetes = {
      source  = "hashicorp/kubernetes"
      version = "~> 2.24"
    }
    helm = {
      source  = "hashicorp/helm"
      version = "~> 2.12"
    }
    google = {
      source  = "hashicorp/google"
      version = "~> 5.10"
    }
  }

  # Uncomment for remote state in GCS
  # backend "gcs" {
  #   bucket = "lexguard-tfstate"
  #   prefix = "terraform/state"
  # }
}

# ── Provider configuration ─────────────────────────────────────────────────────
provider "kubernetes" {
  config_path    = var.deployment_mode == "local" ? "~/.kube/config" : null
  config_context = var.deployment_mode == "local" ? "minikube" : null

  # Cloud mode: use GKE cluster credentials
  host                   = var.deployment_mode == "cloud" ? "https://${google_container_cluster.lexguard[0].endpoint}" : null
  token                  = var.deployment_mode == "cloud" ? data.google_client_config.default[0].access_token : null
  cluster_ca_certificate = var.deployment_mode == "cloud" ? base64decode(google_container_cluster.lexguard[0].master_auth[0].cluster_ca_certificate) : null
}

provider "helm" {
  kubernetes {
    config_path    = var.deployment_mode == "local" ? "~/.kube/config" : null
    config_context = var.deployment_mode == "local" ? "minikube" : null

    host                   = var.deployment_mode == "cloud" ? "https://${google_container_cluster.lexguard[0].endpoint}" : null
    token                  = var.deployment_mode == "cloud" ? data.google_client_config.default[0].access_token : null
    cluster_ca_certificate = var.deployment_mode == "cloud" ? base64decode(google_container_cluster.lexguard[0].master_auth[0].cluster_ca_certificate) : null
  }
}

provider "google" {
  project = var.gcp_project_id
  region  = var.gcp_region
}

# ── GKE cluster (cloud mode only) ─────────────────────────────────────────────
data "google_client_config" "default" {
  count = var.deployment_mode == "cloud" ? 1 : 0
}

resource "google_container_cluster" "lexguard" {
  count    = var.deployment_mode == "cloud" ? 1 : 0
  name     = "lexguard-cluster"
  location = var.gcp_region

  remove_default_node_pool = true
  initial_node_count       = 1

  # Enable workload identity for secure pod-to-GCP-API communication
  workload_identity_config {
    workload_pool = "${var.gcp_project_id}.svc.id.goog"
  }

  # Private cluster for additional security
  private_cluster_config {
    enable_private_nodes    = true
    enable_private_endpoint = false
    master_ipv4_cidr_block  = "172.16.0.0/28"
  }

  ip_allocation_policy {}
}

resource "google_container_node_pool" "lexguard_nodes" {
  count      = var.deployment_mode == "cloud" ? 1 : 0
  name       = "lexguard-node-pool"
  location   = var.gcp_region
  cluster    = google_container_cluster.lexguard[0].name
  node_count = var.gke_node_count

  autoscaling {
    min_node_count = var.gke_node_count
    max_node_count = 20
  }

  node_config {
    machine_type = var.gke_machine_type
    disk_size_gb = 100
    disk_type    = "pd-ssd"

    oauth_scopes = [
      "https://www.googleapis.com/auth/cloud-platform",
    ]

    # Harden nodes
    shielded_instance_config {
      enable_secure_boot          = true
      enable_integrity_monitoring = true
    }

    workload_metadata_config {
      mode = "GKE_METADATA"
    }
  }

  management {
    auto_repair  = true
    auto_upgrade = true
  }
}

# ── Kubernetes namespace ───────────────────────────────────────────────────────
resource "kubernetes_namespace" "lexguard" {
  metadata {
    name = "lexguard"
    labels = {
      "app.kubernetes.io/managed-by" = "terraform"
    }
  }
}

# ── Secrets ────────────────────────────────────────────────────────────────────
resource "kubernetes_secret" "mongodb" {
  metadata {
    name      = "mongodb-secrets"
    namespace = kubernetes_namespace.lexguard.metadata[0].name
  }
  data = {
    MONGO_INITDB_ROOT_USERNAME = var.mongodb_root_username
    MONGO_INITDB_ROOT_PASSWORD = var.mongodb_root_password
  }
  type = "Opaque"
}

resource "kubernetes_secret" "elasticsearch" {
  metadata {
    name      = "elasticsearch-secrets"
    namespace = kubernetes_namespace.lexguard.metadata[0].name
  }
  data = {
    ELASTIC_PASSWORD = var.elasticsearch_password
  }
  type = "Opaque"
}

resource "kubernetes_secret" "api_service" {
  metadata {
    name      = "api-service-secrets"
    namespace = kubernetes_namespace.lexguard.metadata[0].name
  }
  data = {
    MONGODB_URI = "mongodb://${var.mongodb_root_username}:${var.mongodb_root_password}@mongodb.lexguard.svc.cluster.local:27017/lexguard?authSource=admin"
  }
  type = "Opaque"
}

resource "kubernetes_secret" "processing_service" {
  metadata {
    name      = "processing-service-secrets"
    namespace = kubernetes_namespace.lexguard.metadata[0].name
  }
  data = {
    MONGODB_URI = "mongodb://${var.mongodb_root_username}:${var.mongodb_root_password}@mongodb.lexguard.svc.cluster.local:27017/lexguard?authSource=admin"
  }
  type = "Opaque"
}

# ── Helm: ingress-nginx ────────────────────────────────────────────────────────
resource "helm_release" "ingress_nginx" {
  name             = "ingress-nginx"
  repository       = "https://kubernetes.github.io/ingress-nginx"
  chart            = "ingress-nginx"
  version          = "4.9.0"
  namespace        = "ingress-nginx"
  create_namespace = true

  set {
    name  = "controller.replicaCount"
    value = "2"
  }
}

# ── Helm: kube-prometheus-stack (Prometheus + Grafana) ────────────────────────
resource "helm_release" "kube_prometheus_stack" {
  name             = "kube-prometheus-stack"
  repository       = "https://prometheus-community.github.io/helm-charts"
  chart            = "kube-prometheus-stack"
  version          = "55.5.0"
  namespace        = "monitoring"
  create_namespace = true

  values = [file("${path.module}/monitoring-values.yaml")]

  set {
    name  = "grafana.adminPassword"
    value = var.grafana_admin_password
  }
}
