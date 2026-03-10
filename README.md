<div align="center">

# 🛡️ LexGuard

**Open Data Legal Document Anonymization Platform**

*Architecture microservices haute disponibilité pour la Cour de cassation*

[![CI/CD](https://github.com/wamoe/mcp-gouv-agent/actions/workflows/ci-cd.yml/badge.svg)](https://github.com/wamoe/mcp-gouv-agent/actions/workflows/ci-cd.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Node.js](https://img.shields.io/badge/Node.js-20-green.svg)](https://nodejs.org)
[![Python](https://img.shields.io/badge/Python-3.12-blue.svg)](https://python.org)
[![Kubernetes](https://img.shields.io/badge/Kubernetes-1.28-326CE5.svg)](https://kubernetes.io)

</div>

---

## 📋 Table des matières

- [Vue d'ensemble](#-vue-densemble)
- [Architecture](#-architecture)
- [Services](#-services)
- [Prérequis](#-prérequis)
- [Démarrage rapide (local)](#-démarrage-rapide-local)
- [Déploiement Kubernetes](#-déploiement-kubernetes)
- [Infrastructure Terraform](#-infrastructure-terraform)
- [Monitoring](#-monitoring)
- [CI/CD](#-cicd)
- [Sécurité & Hardening](#-sécurité--hardening)
- [Scalabilité](#-scalabilité)

---

## 🎯 Vue d'ensemble

LexGuard est une plateforme microservices conçue pour traiter **3 millions de documents juridiques par an** en les anonymisant automatiquement via NLP avant leur publication en Open Data. Le projet cible les exigences de la Cour de cassation en matière de sécurité, de performance et de conformité RGPD.

| Indicateur               | Valeur cible          |
|--------------------------|-----------------------|
| Débit                    | 3 M documents / an    |
| Latence p99 anonymisation | < 10 s               |
| Disponibilité            | 99.9 %                |
| Taux d'erreur acceptable | < 5 %                 |

---

## 🏗️ Architecture

```
                        ┌─────────────────────────────────────────────┐
                        │               Kubernetes Cluster             │
                        │  Namespace: lexguard                         │
                        │                                              │
  ┌──────────┐          │  ┌─────────────┐    ┌────────────────────┐  │
  │  Client  │─────────▶│  │ Ingress     │───▶│  API Service       │  │
  │ (PDF/TXT)│  HTTPS   │  │ (nginx)     │    │  Node.js / Express │  │
  └──────────┘          │  └─────────────┘    │  HPA: 2–20 pods    │  │
                        │                     └────────┬───────────┘  │
                        │                              │ HTTP POST     │
                        │                     ┌────────▼───────────┐  │
                        │                     │ Processing Service  │  │
                        │                     │ Python / FastAPI    │  │
                        │                     │ spaCy NLP          │  │
                        │                     │ HPA: 3–50 pods     │  │
                        │                     └────────┬───────────┘  │
                        │                              │               │
                        │              ┌───────────────┼──────────┐   │
                        │              │               │          │   │
                        │   ┌──────────▼──┐  ┌─────────▼───────┐  │  │
                        │   │  MongoDB    │  │ Elasticsearch   │  │  │
                        │   │  (données)  │  │ (indexation)    │  │  │
                        │   └─────────────┘  └─────────────────┘  │  │
                        │                                           │  │
                        │  ┌──────────────────────────────────────┐│  │
                        │  │  Prometheus + Grafana (monitoring)   ││  │
                        │  └──────────────────────────────────────┘│  │
                        └─────────────────────────────────────────────┘
```

---

## 🔧 Services

### API Service (`api-service/`) — Node.js 20 + Express

| Endpoint              | Méthode | Description                           |
|-----------------------|---------|---------------------------------------|
| `POST /api/documents` | POST    | Upload PDF ou fichier texte            |
| `GET /api/documents/:id` | GET | Statut d'un document                  |
| `GET /health`         | GET     | Health check (liveness/readiness)     |
| `GET /metrics`        | GET     | Métriques Prometheus                  |

**Fonctionnalités :**
- Validation MIME type + taille (max 20 MB)
- Rate limiting (100 req / 15 min)
- Transmission sécurisée au Processing Service
- Métriques HTTP (latence, compteur par route/status)

### Processing Service (`processing-service/`) — Python 3.12 + FastAPI

| Endpoint    | Méthode | Description                                  |
|-------------|---------|----------------------------------------------|
| `POST /process` | POST | Anonymisation NLP d'un document           |
| `GET /health`   | GET  | Health check                              |
| `GET /metrics`  | GET  | Métriques Prometheus (via instrumentator) |

**Fonctionnalités :**
- Anonymisation via spaCy (`fr_core_news_md`) + patterns regex
- Détection : noms, emails, téléphones, IBANs, SIRET, dates, IPs
- Métriques : taux d'erreur, latence, compteur de documents

---

## 📦 Prérequis

| Outil       | Version   | Usage                          |
|-------------|-----------|--------------------------------|
| Docker      | ≥ 24.0    | Build et run des conteneurs    |
| Node.js     | ≥ 20.0    | Dev API service                |
| Python      | ≥ 3.12    | Dev Processing service         |
| kubectl     | ≥ 1.28    | Déploiement Kubernetes         |
| Minikube    | ≥ 1.32    | Cluster local                  |
| Terraform   | ≥ 1.6     | Provisionnement infrastructure |
| Helm        | ≥ 3.13    | Charts Kubernetes              |

---

## 🚀 Démarrage rapide (local)

### 1. Cloner le dépôt

```bash
git clone https://github.com/wamoe/mcp-gouv-agent.git
cd mcp-gouv-agent
```

### 2. Tests unitaires

```bash
# API Service (Jest)
cd api-service
npm ci
npm test

# Processing Service (pytest)
cd ../processing-service
pip install -r requirements.txt -r requirements-dev.txt
pytest tests/ -v
```

### 3. Lancer avec Docker Compose (développement)

```bash
docker compose up --build
```

> L'API sera disponible sur `http://localhost:3000`

### 4. Envoyer un document de test

```bash
curl -X POST http://localhost:3000/api/documents \
  -F "document=@/chemin/vers/fichier.pdf"
```

---

## ☸️ Déploiement Kubernetes

### Pré-requis : Minikube

```bash
minikube start --cpus=4 --memory=8g
minikube addons enable ingress
minikube addons enable metrics-server
```

### Déploiement manuel

```bash
# Appliquer tous les manifests
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/mongodb/
kubectl apply -f k8s/elasticsearch/
kubectl apply -f k8s/api-service/
kubectl apply -f k8s/processing-service/
kubectl apply -f k8s/ingress.yaml

# Vérifier le déploiement
kubectl get pods -n lexguard
kubectl get hpa   -n lexguard
```

### Vérification des HPAs

```bash
kubectl get hpa -n lexguard
# NAME                       MINPODS   MAXPODS   REPLICAS
# api-service-hpa            2         20        2
# processing-service-hpa     3         50        3
```

---

## 🏗️ Infrastructure Terraform

### Mode local (Minikube)

```bash
cd terraform

terraform init
terraform plan  -var="mongodb_root_password=<secret>" \
                -var="elasticsearch_password=<secret>" \
                -var="grafana_admin_password=<secret>"
terraform apply -auto-approve ...
```

### Mode cloud (GKE)

```bash
terraform apply \
  -var="deployment_mode=cloud" \
  -var="gcp_project_id=my-gcp-project" \
  -var="mongodb_root_password=<secret>" \
  -var="elasticsearch_password=<secret>" \
  -var="grafana_admin_password=<secret>"
```

> ⚠️ **Ne jamais committer les fichiers `.tfvars` contenant des secrets.**

---

## 📊 Monitoring

### Accéder aux dashboards

```bash
# Port-forward Grafana
kubectl port-forward svc/kube-prometheus-stack-grafana 3000:80 -n monitoring

# Port-forward Prometheus
kubectl port-forward svc/kube-prometheus-stack-prometheus 9090:9090 -n monitoring
```

Ouvrir Grafana : `http://localhost:3000`  
Login : `admin` / `<grafana_admin_password>`

### Métriques clés exposées

| Métrique                          | Type      | Description                              |
|-----------------------------------|-----------|------------------------------------------|
| `documents_processed_total`       | Counter   | Documents anonymisés avec succès         |
| `anonymization_errors_total`      | Counter   | Erreurs d'anonymisation (par raison)     |
| `anonymization_duration_seconds`  | Histogram | Durée de traitement par document         |
| `http_requests_total`             | Counter   | Requêtes HTTP (par route/méthode/status) |
| `http_request_duration_seconds`   | Histogram | Latence HTTP                             |

### Alertes configurées

| Alerte                        | Seuil   | Sévérité |
|-------------------------------|---------|----------|
| Taux d'erreur anonymisation   | > 5 %   | Warning  |
| Taux d'erreur anonymisation   | > 20 %  | Critical |
| Débit de traitement faible    | < 0.5/s | Warning  |
| Latence p99                   | > 10 s  | Warning  |
| API HTTP 5xx                  | > 1 %   | Warning  |
| API pods indisponibles        | < 1     | Critical |

---

## 🔄 CI/CD

Le workflow GitHub Actions (`.github/workflows/ci-cd.yml`) se déclenche à chaque push sur `main` ou `develop` :

```
push to main/develop
       │
       ▼
┌──────────────┐    ┌──────────────────┐
│ test-api     │    │ test-processing  │
│ (Jest)       │    │ (pytest)         │
└──────┬───────┘    └────────┬─────────┘
       └────────────┬────────┘
                    ▼
            ┌──────────────┐
            │    build     │
            │ Docker images│
            │ (GHCR)       │
            └──────┬───────┘
                   ▼
          ┌─────────────────┐
          │  security-scan  │
          │  (Trivy SARIF)  │
          └──────┬──────────┘
                 ▼ (main only)
          ┌─────────────────┐
          │     deploy      │
          │   kubectl       │
          │ rolling update  │
          └─────────────────┘
```

### Secrets requis dans GitHub

| Secret         | Description                               |
|----------------|-------------------------------------------|
| `KUBE_CONFIG`  | Kubeconfig base64-encodé (cluster cible)  |
| `GITHUB_TOKEN` | Automatique (push GHCR)                   |

---

## 🔒 Sécurité & Hardening

### Images Docker
- ✅ **Multi-stage build** : aucun outil de compilation dans l'image finale
- ✅ **Non-root user** (UID 1001) dans les deux services
- ✅ **Alpine/slim** : surface d'attaque minimale
- ✅ **dumb-init** : gestion correcte des signaux (pas de PID 1 Node.js)
- ✅ **HEALTHCHECK** intégré

### Kubernetes
- ✅ `allowPrivilegeEscalation: false`
- ✅ `readOnlyRootFilesystem: true` (+ emptyDir pour /tmp)
- ✅ `capabilities: drop: [ALL]`
- ✅ `seccompProfile: RuntimeDefault`
- ✅ `automountServiceAccountToken: false`
- ✅ `runAsNonRoot: true`
- ✅ **TopologySpreadConstraints** : haute disponibilité multi-nœuds

### Réseau
- ✅ Ingress TLS (HTTPS uniquement)
- ✅ Rate limiting Nginx + Express
- ✅ Communication inter-services uniquement via ClusterIP

### Données
- ✅ Secrets Kubernetes (pas de credentials en clair dans les manifests)
- ✅ Secrets Terraform marqués `sensitive = true`
- ✅ `.gitignore` excluant `*.tfvars`, `*-secrets.yaml`, `.env`

---

## 📈 Scalabilité

Pour atteindre l'objectif de **3 millions de documents par an** (≈ 95 docs/min) :

| Composant          | Min pods | Max pods | CPU req | Mem req |
|--------------------|----------|----------|---------|---------|
| API Service        | 2        | 20       | 100m    | 128Mi   |
| Processing Service | 3        | 50       | 250m    | 512Mi   |

Les HPAs déclenchent la mise à l'échelle automatique à 60 % CPU / 75 % mémoire, avec un scaleUp rapide (30s stabilisation) et un scaleDown prudent (5 min stabilisation).

---

## 📄 Licence

MIT © 2024 — LexGuard Project
