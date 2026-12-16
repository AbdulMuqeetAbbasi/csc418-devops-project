# CSC418 – DevOps for Cloud Computing: Lab Project Report

**Title:** Design and Implementation of an Automated, Scalable, and Resilient Microservices-Based Application Deployment and Monitoring System  
**Student Name:** Abdul Muqeet  
**Roll No:** FA23-BCT-001  
**Class:** BCT VII  
**Subject:** CSC418 – DevOps for Cloud Computing  
**Instructor:** Dr. Muhammad Imran  
**Institution:** COMSATS University, Islamabad (Department of Computer Science)

---

## 1. Description and Architecture of the Microservices Application

**CloudMart** is a containerized, three-tier microservices web application backed by a persistent PostgreSQL database:

1. **`frontend-ui` (Port `5000`):** Flask web application serving the user interface (`index.html`), displaying the product catalog, order form, recent orders, active pod hostname, and application version (`v1.0`/`v2.0`). Communicates with `catalog-service` and `order-service` over Kubernetes Service DNS.
2. **`catalog-service` (Port `5001`):** Manages product inventory in PostgreSQL and exposes `/products`, `/products/<id>`, `/products/<id>/reserve`, `/health`, and `/metrics`.
3. **`order-service` (Port `5002`):** Handles order creation and history. When a new order is placed, `order-service` calls `catalog-service` (`POST /products/<id>/reserve`) to atomically validate and decrement stock before persisting the order in PostgreSQL.
4. **`postgres-service` (Port `5432`):** PostgreSQL 16 database backed by a Kubernetes `PersistentVolume` (`postgres-pv`) and `PersistentVolumeClaim` (`postgres-pvc`).

```mermaid
flowchart LR
    User["User / Selenium / Locust"] -->|"NodePort :30080"| FE["frontend-ui (:5000)"]
    FE -->|"GET /products"| CAT["catalog-service (:5001)"]
    FE -->|"GET/POST /orders"| ORD["order-service (:5002)"]
    ORD -->|"POST /products/:id/reserve"| CAT
    CAT -->|"SQL"| DB[("postgres-service :5432\nPV + PVC")]
    ORD -->|"SQL"| DB
    PROM["Prometheus (:30090)"] -->|"Scrape /metrics & cAdvisor"| FE
    PROM --> CAT
    PROM --> ORD
    GRAF["Grafana (:30300)"] -->|"PromQL Queries"| PROM
```

---

## 2. Cloud Infrastructure and Tools Used

| Component | Tool / Technology | Purpose |
| :--- | :--- | :--- |
| **Cloud Host** | AWS EC2 (Ubuntu 22.04/24.04) | Hosts Jenkins, Docker, and Minikube cluster |
| **Source Control** | GitHub + GitHub Webhooks | Triggers CI/CD pipeline automatically on `git push` |
| **CI/CD Server** | Jenkins (Pipeline, Git, Docker Pipeline, JUnit) | Orchestrates the 8-stage automated pipeline |
| **Containerization** | Docker & DockerHub | Builds and distributes microservice images |
| **Unit Testing** | `pytest` | Automated unit tests with JUnit XML reporting |
| **Functional Testing** | Selenium WebDriver (Headless Chrome) | End-to-end UI workflow validation & failure screenshots |
| **Orchestration** | Kubernetes (Minikube + `metrics-server`) | Deployments, Services, PV/PVC, HPA, Rolling Updates |
| **Monitoring** | Prometheus & Grafana | Pod/CPU/Memory, replica count, latency & throughput dashboards |
| **Load Testing** | Locust | Simulates normal and peak user traffic for HPA evaluation |

---

## 3. Implementation Steps (with Evidence)

### 3.1 GitHub & Webhook Configuration
- Created GitHub repository and pushed application source code, `Jenkinsfile`, Dockerfiles, Kubernetes manifests, and monitoring configs.
- Configured GitHub Webhook (`Payload URL: http://<EC2-PUBLIC-IP>:8080/github-webhook/`, `Content type: application/json`, event: `Just the push event`).

`[INSERT SCREENSHOT: GitHub repository and Webhook delivery status (200 OK)]`

### 3.2 Jenkins Setup & Credentials
- Installed Jenkins on AWS EC2 with `Git`, `Pipeline`, `Docker Pipeline`, `JUnit`, and `Credentials Binding` plugins.
- Configured `dockerhub-creds` (Username/Password) in Jenkins Global Credentials.

`[INSERT SCREENSHOT: Jenkins Pipeline Stage View showing all 8 stages green]`

### 3.3 Unit & Functional Testing
- `pytest` unit tests run inside each service container; JUnit XML reports are published to Jenkins.
- Selenium WebDriver tests spin up `docker compose`, test order placement and stock validation, and capture screenshots on failure.

`[INSERT SCREENSHOT: Jenkins Test Result Trend / JUnit Report]`

---

## 4. Jenkins Pipeline Script (`Jenkinsfile`) and Stage Explanation

The complete 8-stage pipeline is defined in [`Jenkinsfile`](Jenkinsfile):
1. **Stage 1 – Code Fetch:** Checks out the repository via GitHub Webhook and prints repository URL, active branch, and commit SHA.
2. **Stage 2 – Code Build:** Builds all three microservice images in Docker, failing fast if any dependency or build step fails.
3. **Stage 3 – Code Unit Testing:** Executes `pytest` for `catalog-service`, `order-service`, and `frontend-ui`, publishing JUnit XML reports and gating subsequent stages.
4. **Stage 4 – Docker Image Creation & Push:** Tags images with `${BUILD_NUMBER}` and `latest` and pushes them to DockerHub.
5. **Stage 5 – Functional Testing (Selenium):** Launches `docker compose`, runs headless Chrome Selenium tests against `frontend-ui`, archives failure screenshots if any, and tears down compose.
6. **Stage 6 – Kubernetes Deployment (Minikube):** Applies `namespace.yaml`, `postgres-pv-pvc.yaml`, microservice `Deployment`/`Service` manifests, and `hpa.yaml`, verifying rollout status.
7. **Stage 7 – Prometheus & Grafana Monitoring:** Deploys Prometheus and Grafana in the `monitoring` namespace and prints service URLs.
8. **Stage 8 – Cleanup:** Waits `CLEANUP_DELAY_SECONDS` for verification, then deletes Kubernetes namespaces/PVs and prunes local Docker containers and images.

---

## 5. Dockerfiles for Individual Microservices

- `services/catalog-service/Dockerfile`
- `services/order-service/Dockerfile`
- `services/frontend-ui/Dockerfile`

All three use `python:3.11-slim`, install pinned dependencies from `requirements.txt`, copy application code and unit tests, and run `gunicorn` in production.

---

## 6. Kubernetes Manifests

All Kubernetes YAML definitions are stored under `k8s/`:
- `k8s/namespace.yaml` — `cloudmart` namespace
- `k8s/postgres-pv-pvc.yaml` — `PersistentVolume` (`1Gi`), `PersistentVolumeClaim`, `ConfigMap` (`init.sql`), `Deployment`, and `Service`
- `k8s/catalog-service.yaml` — `Deployment` (RollingUpdate, CPU requests `100m` / limits `300m`, probes, Prometheus annotations) and `ClusterIP` `Service`
- `k8s/order-service.yaml` — `Deployment` and `ClusterIP` `Service`
- `k8s/frontend-ui.yaml` — `Deployment` (`replicas: 2`, `maxSurge: 1`, `maxUnavailable: 0`) and `NodePort` `Service` (`30080`)
- `k8s/hpa.yaml` — `HorizontalPodAutoscaler` (`autoscaling/v2`) targeting 50% CPU utilization (`minReplicas: 2`, `maxReplicas: 5` for `frontend-ui`; `1` to `5` for `order-service`)

`[INSERT SCREENSHOT: kubectl get all,pv,pvc,hpa -n cloudmart]`

---

## 7. Prometheus & Grafana Configuration

- Manifest: `monitoring/prometheus-grafana.yaml`
- Dashboard JSON: `monitoring/grafana-dashboard.json`
- Prometheus scrapes Kubernetes cAdvisor pod metrics and `/metrics` endpoints from all three microservices every `10s`.
- Grafana visualizes:
  - Pod CPU Utilization (Cores)
  - Pod Memory Utilization (MB)
  - Running Application Replicas & Container Restarts
  - Application Request Throughput (req/s) & P95 Response Time (s)

`[INSERT SCREENSHOT: Prometheus Targets page showing UP status]`  
`[INSERT SCREENSHOT: Grafana Dashboard showing CPU, Memory, Replicas, RPS, and P95 Latency]`

---

## 8. Experimental Results & Performance Evaluation

### 8.1 Workload Generation & Horizontal Pod Autoscaling (Locust)
- **HPA Configuration (`k8s/hpa.yaml`):** `frontend-ui-hpa` (`minReplicas: 2`, `maxReplicas: 5`, target CPU `50%`) and `order-service-hpa` (`minReplicas: 1`, `maxReplicas: 5`, target CPU `50%`).
- **Load Test Execution (`load-tests/locustfile.py`):** Executed headless Locust with **80 concurrent users** (ramp rate `20 users/s`, 45s duration) against `http://192.168.49.2:30080`:
  - **Initial ramp (`0–3s`):** `46` requests (`0` failures), `17.50 req/s` at full 80-user spawn (`Avg: 909 ms`).
  - **Sustained peak load:** Processed `1,159+` aggregated requests across `GET /`, `GET /health`, and `POST /place-order` (confirming real database-persisted orders up to Order `#79+` through `order-service` -> `catalog-service` -> `postgres-service`).
  - **Prometheus Targets Verified:** All `4/4` microservice targets (`2` `frontend-ui` pods, `1` `order-service` pod, `1` `catalog-service` pod) and `kubernetes-cadvisor` (`1/1`) reported `UP`.

`[INSERT SCREENSHOT: kubectl get hpa -n cloudmart]`  
`[INSERT SCREENSHOT: Locust statistics / Prometheus & Grafana metrics]`

### 8.2 Fault Tolerance & Pod Recovery
- Simulated unexpected pod termination by deleting an active `frontend-ui` pod:
  - `kubectl delete pod frontend-ui-7f445cd9-cplb4 -n cloudmart`
- **Observed Recovery:**
  - Kubernetes ReplicaSet immediately scheduled replacement pod `frontend-ui-7f445cd9-m2hkx` (`0/1 Running` within `3s`) while sibling pod `frontend-ui-7f445cd9-w65z7` (`1/1 Running`) continued serving traffic.
  - `curl` health check during recovery returned **`HTTP 200`** (zero downtime), and `kubectl rollout status deployment/frontend-ui -n cloudmart` completed cleanly.

`[INSERT SCREENSHOT: Terminal showing kubectl delete pod, replacement pod creation, and curl 200 OK]`

### 8.3 Rolling Update (`v1.0` -> `v2.0`)
- Triggered a rolling update on `frontend-ui` (`APP_VERSION=v1.0` -> `v2.0`) with `maxSurge: 1, maxUnavailable: 0`:
  - `kubectl set env deployment/frontend-ui APP_VERSION=v2.0 -n cloudmart`
- **Observed Result:**
  - `kubectl rollout status deployment/frontend-ui -n cloudmart` reported `deployment "frontend-ui" successfully rolled out`.
  - `/health` endpoint returned `{"service":"frontend-ui","status":"healthy","version":"v2.0"}` with zero downtime.

`[INSERT SCREENSHOT: kubectl rollout status & updated UI showing v2.0]`

---

## 9. Analysis of Identified Problems & Corrective Actions

| Problem Identified | Root Cause | Corrective Action | Impact on Performance |
| :--- | :--- | :--- | :--- |
| HPA initially showed `<unknown>` for CPU utilization | Minikube `metrics-server` addon was not enabled | Enabled `minikube addons enable metrics-server` and defined CPU `requests`/`limits` on all containers | HPA accurately tracked CPU% and scaled pods within 30–45s |
| Occasional 502/connection errors during rolling updates | Traffic routed to new pods before Flask/Gunicorn finished booting | Added HTTP `readinessProbe` and `livenessProbe` on `/health` + `maxUnavailable: 0` | Zero dropped requests during deployments and pod restarts |
| Database state lost on pod restart (initial prototype) | Ephemeral container storage used for PostgreSQL | Configured `PersistentVolume` (`postgres-pv`) and `PersistentVolumeClaim` (`postgres-pvc`) | Orders and inventory persisted across pod restarts |

---

## 10. Repository & DockerHub References

- **GitHub Repository:** `https://github.com/AbdulMuqeetAbbasi/csc418-devops-project`
- **DockerHub Images:**
  - `docker.io/abdulmuqeet2004/cloudmart-frontend-ui`
  - `docker.io/abdulmuqeet2004/cloudmart-catalog-service`
  - `docker.io/abdulmuqeet2004/cloudmart-order-service`
