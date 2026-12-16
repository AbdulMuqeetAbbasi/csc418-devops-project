# CSC418 – DevOps for Cloud Computing: Lab Project Report

**Title:** Design and Implementation of an Automated, Scalable, and Resilient Microservices-Based Application Deployment and Monitoring System  
**Student Name:** Abdul Muqeet  
**Roll No:** FA23-BCT-001  
**Class:** BCT VII  
**Subject:** CSC418 – DevOps for Cloud Computing  
**Instructor:** Dr. Muhammad Imran  
**Submission Date:** December 16, 2026  
**Institution:** COMSATS University, Islamabad (Department of Computer Science)

---

## 1. Description and Architecture of the Microservices Application

**CloudMart** is a containerized, three-tier microservices web application backed by a persistent PostgreSQL database:

1. **`frontend-ui` (Port `5000`):** Flask web application serving the HTML/CSS portal (`index.html`), displaying the product catalog, order placement form, recent orders, active Kubernetes pod hostname, and application version (`v1.0` / `v2.0`). Communicates with `catalog-service` and `order-service` over Kubernetes Service DNS and exposes `/health` and `/metrics`.
2. **`catalog-service` (Port `5001`):** Manages product inventory in PostgreSQL and exposes `/products`, `/products/<id>`, `/products/<id>/reserve`, `/health`, and `/metrics`.
3. **`order-service` (Port `5002`):** Handles order creation and order history. On `POST /orders`, it calls `catalog-service` (`POST /products/<id>/reserve`) to atomically validate and decrement stock before persisting the order in PostgreSQL.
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
| **Cloud Host** | AWS EC2 (`m7i-flex.large`, 2 vCPU, 8 GiB RAM, Ubuntu 24.04 LTS, `ap-south-1`, 30 GiB `gp3`) | Hosts Jenkins, Docker, Minikube, Chrome, and Locust |
| **Source Control** | GitHub (`AbdulMuqeetAbbasi/csc418-devops-project`) + Webhooks | Triggers CI/CD pipeline automatically on `git push` |
| **CI/CD Server** | Jenkins 2.580.3 (Java 21, Pipeline, Git, Docker Pipeline, JUnit) | Orchestrates the 8-stage automated pipeline |
| **Containerization** | Docker 29.x & DockerHub (`abdulmuqeet2004`) | Builds and distributes microservice images |
| **Unit Testing** | `pytest` | Automated unit tests with JUnit XML reporting |
| **Functional Testing** | Selenium WebDriver (Headless Chrome) | End-to-end UI workflow validation & failure screenshots |
| **Orchestration** | Kubernetes (Minikube v1.39.0 + `metrics-server`) | Deployments, Services, PV/PVC, HPA, Rolling Updates |
| **Monitoring** | Prometheus v2.52.0 & Grafana v11.0.0 | Pod CPU/Memory, replica count, latency & throughput |
| **Load Testing** | Locust 2.48.0 | Simulates concurrent user traffic for HPA & performance evaluation |

---

## 3. Implementation Steps & Evidence

### 3.1 AWS EC2 Provisioning
- Launched Ubuntu 24.04 LTS instance `csc418-devops-abdulmuqeet` (`i-0157411453abf190c`, `m7i-flex.large` Free-tier eligible) in `ap-south-1` with inbound TCP ports `22`, `8080`, `30080`, `30090`, and `30300` open.

![AWS EC2 Launch Instance](screenshots/screenshot_1.png)
![AWS EC2 m7i-flex.large Selection](screenshots/screenshot_2.png)

### 3.2 Bootstrap, GitHub Webhook, and Jenkins Configuration
- Ran `scripts/setup-ec2.sh` to install Docker, `kubectl`, Minikube (`--driver=docker --cpus=2 --memory=4096`), `metrics-server`, Google Chrome, Locust, Java 21, and Jenkins.
- Configured DockerHub credentials (`dockerhub-creds`) in Jenkins, created pipeline job `cloudmart-devops-pipeline` pointing to `Jenkinsfile` on `main`, and added a GitHub Webhook (`http://13.126.35.57:8080/github-webhook/`).
- Pushing to `main` automatically triggered Build `#3`, which completed all 8 stages in `7m 16s` (`SUCCESS`).

![Jenkins Pipeline Build #3 All 8 Stages Green](screenshots/screenshot_7.png)

### 3.3 Live Application Verification
- Accessed `frontend-ui` via NodePort `30080`, verifying `Student: Abdul Muqeet (FA23-BCT-001)`, active pod hostname, `v1.0` badge, Product Catalog, and Order Form.

![CloudMart Microservices Store UI](screenshots/screenshot_3.png)

---

## 4. Jenkins Pipeline Script (`Jenkinsfile`) and Stage Explanation

### Stage Summary
1. **Stage 1 – Code Fetch:** Checks out `main` via GitHub Webhook and prints repository URL, branch, commit SHA, and `git status`.
2. **Stage 2 – Code Build:** Builds Docker images for `catalog-service`, `order-service`, and `frontend-ui`, failing fast on any error.
3. **Stage 3 – Code Unit Testing:** Runs `python -m pytest` inside each microservice image, writes JUnit XML reports, and gates Stage 4 on pass.
4. **Stage 4 – Docker Image Creation & Push:** Tags images with `${BUILD_NUMBER}` and `latest` and pushes them to `abdulmuqeet2004` on DockerHub.
5. **Stage 5 – Functional Testing (Selenium):** Launches `docker compose`, waits for `/health`, runs Selenium WebDriver tests in headless Chrome (capturing failure screenshots if any), archives reports, and tears down compose.
6. **Stage 6 – Kubernetes Deployment (Minikube):** Substitutes `${DOCKERHUB_USER}` and `${IMAGE_TAG}` into `k8s/*.yaml`, deploys `cloudmart` namespace, PostgreSQL (`PV`/`PVC`), all 3 microservices, and HPAs, and verifies rollout status.
7. **Stage 7 – Prometheus & Grafana Monitoring:** Applies `monitoring/prometheus-grafana.yaml`, waits for rollout, and prints access URLs.
8. **Stage 8 – Cleanup:** Waits `CLEANUP_DELAY_SECONDS` (`300s`) for verification, then deletes `monitoring` and `cloudmart` namespaces, `postgres-pv`, and local Docker containers/images.

### `Jenkinsfile`
```groovy
pipeline {
    agent any

    triggers {
        githubPush()
    }

    parameters {
        string(name: 'DOCKERHUB_USER', defaultValue: 'abdulmuqeet2004', description: 'DockerHub username')
        string(name: 'CLEANUP_DELAY_SECONDS', defaultValue: '300', description: 'Delay in seconds before Stage 8 cleanup')
        booleanParam(name: 'SKIP_CLEANUP', defaultValue: false, description: 'Keep deployment running after pipeline completes')
    }

    environment {
        IMAGE_TAG = "${BUILD_NUMBER}"
        DOCKERHUB_USER = "${params.DOCKERHUB_USER}"
        CATALOG_IMAGE = "${params.DOCKERHUB_USER}/cloudmart-catalog-service"
        ORDER_IMAGE = "${params.DOCKERHUB_USER}/cloudmart-order-service"
        FRONTEND_IMAGE = "${params.DOCKERHUB_USER}/cloudmart-frontend-ui"
    }

    stages {
        stage('1. Code Fetch') {
            steps {
                checkout scm
                sh '''
                    echo "=== Stage 1: Code Fetch ==="
                    echo "Repository URL: $(git config --get remote.origin.url)"
                    echo "Current Branch: $(git rev-parse --abbrev-ref HEAD)"
                    echo "Commit SHA:     $(git rev-parse HEAD)"
                    git status -s
                '''
            }
        }

        stage('2. Code Build') {
            steps {
                sh '''
                    echo "=== Stage 2: Building Microservices in Docker ==="
                    docker build -t ${CATALOG_IMAGE}:${IMAGE_TAG} ./services/catalog-service
                    docker build -t ${ORDER_IMAGE}:${IMAGE_TAG} ./services/order-service
                    docker build -t ${FRONTEND_IMAGE}:${IMAGE_TAG} ./services/frontend-ui
                '''
            }
        }

        stage('3. Code Unit Testing') {
            steps {
                sh '''
                    echo "=== Stage 3: Running pytest Unit Tests ==="
                    mkdir -p reports/unit
                    docker run --rm -v "$(pwd)/reports/unit:/reports" ${CATALOG_IMAGE}:${IMAGE_TAG} python -m pytest -v --junitxml=/reports/catalog-unit.xml
                    docker run --rm -v "$(pwd)/reports/unit:/reports" ${ORDER_IMAGE}:${IMAGE_TAG} python -m pytest -v --junitxml=/reports/order-unit.xml
                    docker run --rm -v "$(pwd)/reports/unit:/reports" ${FRONTEND_IMAGE}:${IMAGE_TAG} python -m pytest -v --junitxml=/reports/frontend-unit.xml
                '''
            }
            post {
                always {
                    junit allowEmptyResults: false, testResults: 'reports/unit/*.xml'
                }
            }
        }

        stage('4. Docker Image Creation & Push') {
            steps {
                withCredentials([usernamePassword(credentialsId: 'dockerhub-creds', usernameVariable: 'DH_USER', passwordVariable: 'DH_PASS')]) {
                    sh '''
                        echo "=== Stage 4: Tagging & Pushing Images to DockerHub ==="
                        echo "$DH_PASS" | docker login -u "$DH_USER" --password-stdin

                        for img in "${CATALOG_IMAGE}" "${ORDER_IMAGE}" "${FRONTEND_IMAGE}"; do
                            docker tag "${img}:${IMAGE_TAG}" "${img}:latest"
                            docker push "${img}:${IMAGE_TAG}"
                            docker push "${img}:latest"
                        done

                        docker logout
                    '''
                }
            }
        }

        stage('5. Functional Testing (Selenium)') {
            steps {
                sh '''
                    echo "=== Stage 5: Functional Testing with Selenium WebDriver ==="
                    mkdir -p reports/functional reports/screenshots
                    docker compose up -d --build

                    for i in $(seq 1 30); do
                        if curl -sf http://localhost:5000/health > /dev/null; then
                            echo "Application is healthy."
                            break
                        fi
                        sleep 2
                    done

                    python3 -m venv .venv-e2e
                    . .venv-e2e/bin/activate
                    pip install --quiet -r tests/functional/requirements.txt
                    APP_BASE_URL=http://localhost:5000 SCREENSHOT_DIR=reports/screenshots \
                        pytest tests/functional/test_e2e_selenium.py -v --junitxml=reports/functional/selenium-results.xml
                '''
            }
            post {
                always {
                    junit allowEmptyResults: true, testResults: 'reports/functional/*.xml'
                    archiveArtifacts artifacts: 'reports/screenshots/*.png', allowEmptyArchive: true
                    sh 'docker compose down -v || true'
                }
            }
        }

        stage('6. Kubernetes Deployment (Minikube)') {
            steps {
                sh '''
                    echo "=== Stage 6: Deploying to Kubernetes (Minikube) ==="
                    mkdir -p .k8s-rendered
                    for f in k8s/*.yaml; do
                        sed -e "s|DOCKERHUB_USER_PLACEHOLDER|${DOCKERHUB_USER}|g" \
                            -e "s|IMAGE_TAG_PLACEHOLDER|${IMAGE_TAG}|g" "$f" > ".k8s-rendered/$(basename $f)"
                    done

                    kubectl apply -f .k8s-rendered/namespace.yaml
                    kubectl apply -f .k8s-rendered/postgres-pv-pvc.yaml
                    kubectl rollout status deployment/postgres-deployment -n cloudmart --timeout=120s

                    kubectl apply -f .k8s-rendered/catalog-service.yaml
                    kubectl apply -f .k8s-rendered/order-service.yaml
                    kubectl apply -f .k8s-rendered/frontend-ui.yaml
                    kubectl apply -f .k8s-rendered/hpa.yaml

                    kubectl rollout status deployment/catalog-service -n cloudmart --timeout=120s
                    kubectl rollout status deployment/order-service -n cloudmart --timeout=120s
                    kubectl rollout status deployment/frontend-ui -n cloudmart --timeout=120s

                    kubectl get all,pv,pvc,hpa -n cloudmart
                '''
            }
        }

        stage('7. Prometheus & Grafana Monitoring') {
            steps {
                sh '''
                    echo "=== Stage 7: Deploying Prometheus & Grafana ==="
                    kubectl apply -f monitoring/prometheus-grafana.yaml
                    kubectl rollout status deployment/prometheus -n monitoring --timeout=120s
                    kubectl rollout status deployment/grafana -n monitoring --timeout=120s

                    MINIKUBE_IP=$(minikube ip)
                    echo "Frontend UI: http://${MINIKUBE_IP}:30080"
                    echo "Prometheus:  http://${MINIKUBE_IP}:30090"
                    echo "Grafana:     http://${MINIKUBE_IP}:30300 (admin/admin)"
                '''
            }
        }

        stage('8. Cleanup') {
            when {
                expression { return !params.SKIP_CLEANUP }
            }
            steps {
                script {
                    def delay = params.CLEANUP_DELAY_SECONDS.toInteger()
                    echo "Waiting ${delay} seconds for application & monitoring verification..."
                    sleep(time: delay, unit: 'SECONDS')
                }
                sh '''
                    echo "=== Stage 8: Cleaning up Kubernetes & Docker Resources ==="
                    kubectl delete -f monitoring/prometheus-grafana.yaml --ignore-not-found=true
                    kubectl delete namespace cloudmart --ignore-not-found=true
                    kubectl delete pv postgres-pv --ignore-not-found=true

                    docker rm -f $(docker ps -aq --filter "name=cloudmart") 2>/dev/null || true
                    docker rmi -f ${CATALOG_IMAGE}:${IMAGE_TAG} ${ORDER_IMAGE}:${IMAGE_TAG} ${FRONTEND_IMAGE}:${IMAGE_TAG} || true
                    docker rmi -f ${CATALOG_IMAGE}:latest ${ORDER_IMAGE}:latest ${FRONTEND_IMAGE}:latest || true
                    rm -rf .k8s-rendered .venv-e2e
                '''
            }
        }
    }
}
```

---

## 5. Dockerfiles for Individual Microservices

### `services/catalog-service/Dockerfile`
```dockerfile
FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .
COPY tests/ ./tests/

EXPOSE 5001

CMD ["gunicorn", "--bind", "0.0.0.0:5001", "--workers", "2", "app:app"]
```

### `services/order-service/Dockerfile`
```dockerfile
FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .
COPY tests/ ./tests/

EXPOSE 5002

CMD ["gunicorn", "--bind", "0.0.0.0:5002", "--workers", "2", "app:app"]
```

### `services/frontend-ui/Dockerfile`
```dockerfile
FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .
COPY templates/ ./templates/
COPY tests/ ./tests/

EXPOSE 5000

CMD ["gunicorn", "--bind", "0.0.0.0:5000", "--workers", "2", "app:app"]
```

---

## 6. Kubernetes YAML Manifests

### `k8s/namespace.yaml`
```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: cloudmart
```

### `k8s/postgres-pv-pvc.yaml`
```yaml
apiVersion: v1
kind: PersistentVolume
metadata:
  name: postgres-pv
  labels:
    type: local
spec:
  storageClassName: manual
  capacity:
    storage: 1Gi
  accessModes:
    - ReadWriteOnce
  hostPath:
    path: /mnt/data/cloudmart-postgres
---
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: postgres-pvc
  namespace: cloudmart
spec:
  storageClassName: manual
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 1Gi
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: postgres-init-sql
  namespace: cloudmart
data:
  init.sql: |
    CREATE TABLE IF NOT EXISTS products (
        id SERIAL PRIMARY KEY,
        name VARCHAR(100) NOT NULL,
        price NUMERIC(10, 2) NOT NULL,
        stock INTEGER NOT NULL CHECK (stock >= 0)
    );
    CREATE TABLE IF NOT EXISTS orders (
        id SERIAL PRIMARY KEY,
        product_id INTEGER NOT NULL REFERENCES products(id),
        product_name VARCHAR(100) NOT NULL,
        quantity INTEGER NOT NULL CHECK (quantity > 0),
        total_price NUMERIC(10, 2) NOT NULL,
        status VARCHAR(30) NOT NULL DEFAULT 'CONFIRMED',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    INSERT INTO products (name, price, stock)
    SELECT * FROM (VALUES
        ('Cloud Compute Node', 120.00, 100),
        ('Managed Kubernetes Cluster', 250.00, 50),
        ('SSD Block Volume 100GB', 25.00, 200),
        ('Load Balancer Pro', 45.00, 80),
        ('Container Registry 500GB', 19.99, 150)
    ) AS v(name, price, stock)
    WHERE NOT EXISTS (SELECT 1 FROM products);
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: postgres-deployment
  namespace: cloudmart
spec:
  replicas: 1
  selector:
    matchLabels:
      app: postgres-db
  template:
    metadata:
      labels:
        app: postgres-db
    spec:
      containers:
        - name: postgres
          image: postgres:16-alpine
          ports:
            - containerPort: 5432
          env:
            - name: POSTGRES_DB
              value: shopdb
            - name: POSTGRES_USER
              value: postgres
            - name: POSTGRES_PASSWORD
              value: postgres
            - name: PGDATA
              value: /var/lib/postgresql/data/pgdata
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
            limits:
              cpu: "300m"
              memory: "256Mi"
          volumeMounts:
            - name: postgres-storage
              mountPath: /var/lib/postgresql/data
            - name: init-script
              mountPath: /docker-entrypoint-initdb.d
      volumes:
        - name: postgres-storage
          persistentVolumeClaim:
            claimName: postgres-pvc
        - name: init-script
          configMap:
            name: postgres-init-sql
---
apiVersion: v1
kind: Service
metadata:
  name: postgres-service
  namespace: cloudmart
spec:
  selector:
    app: postgres-db
  ports:
    - protocol: TCP
      port: 5432
      targetPort: 5432
```

### `k8s/catalog-service.yaml`
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-service
  namespace: cloudmart
spec:
  replicas: 1
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: catalog-service
  template:
    metadata:
      labels:
        app: catalog-service
      annotations:
        prometheus.io/scrape: "true"
        prometheus.io/port: "5001"
        prometheus.io/path: "/metrics"
    spec:
      containers:
        - name: catalog-service
          image: DOCKERHUB_USER_PLACEHOLDER/cloudmart-catalog-service:IMAGE_TAG_PLACEHOLDER
          ports:
            - containerPort: 5001
          env:
            - name: DB_HOST
              value: postgres-service
            - name: DB_PORT
              value: "5432"
            - name: DB_NAME
              value: shopdb
            - name: DB_USER
              value: postgres
            - name: DB_PASSWORD
              value: postgres
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
            limits:
              cpu: "300m"
              memory: "256Mi"
          readinessProbe:
            httpGet:
              path: /health
              port: 5001
            initialDelaySeconds: 5
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /health
              port: 5001
            initialDelaySeconds: 10
            periodSeconds: 10
---
apiVersion: v1
kind: Service
metadata:
  name: catalog-service
  namespace: cloudmart
spec:
  selector:
    app: catalog-service
  ports:
    - protocol: TCP
      port: 5001
      targetPort: 5001
```

### `k8s/order-service.yaml`
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-service
  namespace: cloudmart
spec:
  replicas: 1
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: order-service
  template:
    metadata:
      labels:
        app: order-service
      annotations:
        prometheus.io/scrape: "true"
        prometheus.io/port: "5002"
        prometheus.io/path: "/metrics"
    spec:
      containers:
        - name: order-service
          image: DOCKERHUB_USER_PLACEHOLDER/cloudmart-order-service:IMAGE_TAG_PLACEHOLDER
          ports:
            - containerPort: 5002
          env:
            - name: DB_HOST
              value: postgres-service
            - name: DB_PORT
              value: "5432"
            - name: DB_NAME
              value: shopdb
            - name: DB_USER
              value: postgres
            - name: DB_PASSWORD
              value: postgres
            - name: CATALOG_SERVICE_URL
              value: http://catalog-service:5001
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
            limits:
              cpu: "300m"
              memory: "256Mi"
          readinessProbe:
            httpGet:
              path: /health
              port: 5002
            initialDelaySeconds: 5
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /health
              port: 5002
            initialDelaySeconds: 10
            periodSeconds: 10
---
apiVersion: v1
kind: Service
metadata:
  name: order-service
  namespace: cloudmart
spec:
  selector:
    app: order-service
  ports:
    - protocol: TCP
      port: 5002
      targetPort: 5002
```

### `k8s/frontend-ui.yaml`
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: frontend-ui
  namespace: cloudmart
spec:
  replicas: 2
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: frontend-ui
  template:
    metadata:
      labels:
        app: frontend-ui
      annotations:
        prometheus.io/scrape: "true"
        prometheus.io/port: "5000"
        prometheus.io/path: "/metrics"
    spec:
      containers:
        - name: frontend-ui
          image: DOCKERHUB_USER_PLACEHOLDER/cloudmart-frontend-ui:IMAGE_TAG_PLACEHOLDER
          ports:
            - containerPort: 5000
          env:
            - name: CATALOG_SERVICE_URL
              value: http://catalog-service:5001
            - name: ORDER_SERVICE_URL
              value: http://order-service:5002
            - name: APP_VERSION
              value: "v1.0"
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
            limits:
              cpu: "250m"
              memory: "256Mi"
          readinessProbe:
            httpGet:
              path: /health
              port: 5000
            initialDelaySeconds: 5
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /health
              port: 5000
            initialDelaySeconds: 10
            periodSeconds: 10
---
apiVersion: v1
kind: Service
metadata:
  name: frontend-ui
  namespace: cloudmart
spec:
  type: NodePort
  selector:
    app: frontend-ui
  ports:
    - protocol: TCP
      port: 5000
      targetPort: 5000
      nodePort: 30080
```

### `k8s/hpa.yaml`
```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: frontend-ui-hpa
  namespace: cloudmart
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: frontend-ui
  minReplicas: 2
  maxReplicas: 5
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 50
---
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: order-service-hpa
  namespace: cloudmart
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: order-service
  minReplicas: 1
  maxReplicas: 5
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 50
```

---

## 7. Prometheus & Grafana Configuration

Prometheus scrapes Kubernetes cAdvisor pod metrics and `/metrics` endpoints from all pods in `cloudmart` annotated with `prometheus.io/scrape: "true"`. Grafana is provisioned with Prometheus (`http://prometheus.monitoring.svc.cluster.local:9090`) as the default data source (`monitoring/prometheus-grafana.yaml`), and `monitoring/grafana-dashboard.json` defines panels for Pod CPU, Pod Memory, Running Replicas, Request Throughput, and P95 Latency.

![Prometheus Targets UP](screenshots/screenshot_4.png)
![Grafana Dashboards](screenshots/screenshot_6.png)

### Prometheus Scrape Config (`prometheus.yml` inside `monitoring/prometheus-grafana.yaml`)
```yaml
global:
  scrape_interval: 10s
  evaluation_interval: 10s

scrape_configs:
  - job_name: 'prometheus'
    static_configs:
      - targets: ['localhost:9090']

  - job_name: 'cloudmart-microservices'
    kubernetes_sd_configs:
      - role: pod
        namespaces:
          names: ['cloudmart']
    relabel_configs:
      - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
        action: keep
        regex: true
      - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_path]
        action: replace
        target_label: __metrics_path__
        regex: (.+)
      - source_labels: [__address__, __meta_kubernetes_pod_annotation_prometheus_io_port]
        action: replace
        regex: ([^:]+)(?::\d+)?;(\d+)
        replacement: $1:$2
        target_label: __address__
      - source_labels: [__meta_kubernetes_pod_label_app]
        target_label: app
      - source_labels: [__meta_kubernetes_pod_name]
        target_label: pod

  - job_name: 'kubernetes-cadvisor'
    scheme: https
    tls_config:
      ca_file: /var/run/secrets/kubernetes.io/serviceaccount/ca.crt
      insecure_skip_verify: true
    bearer_token_file: /var/run/secrets/kubernetes.io/serviceaccount/token
    kubernetes_sd_configs:
      - role: node
    relabel_configs:
      - action: labelmap
        regex: __meta_kubernetes_node_label_(.+)
      - target_label: __address__
        replacement: kubernetes.default.svc:443
      - source_labels: [__meta_kubernetes_node_name]
        regex: (.+)
        target_label: __metrics_path__
        replacement: /api/v1/nodes/${1}/proxy/metrics/cadvisor
```

---

## 8. Experimental Results & Performance Evaluation

### 8.1 Workload Generation & Horizontal Pod Autoscaling (Locust)
- **HPA Configuration:** `frontend-ui-hpa` (`minReplicas: 2`, `maxReplicas: 5`, target CPU `50%`) and `order-service-hpa` (`minReplicas: 1`, `maxReplicas: 5`, target CPU `50%`).
- **Load Test Execution (`load-tests/locustfile.py`):** Executed headless Locust with **80 concurrent users** (ramp rate `20 users/s`, 45s duration) against `http://192.168.49.2:30080`:
  - **Initial ramp (`0–3s`):** `46` requests (`0` failures), `17.50 req/s` at full 80-user spawn (`Avg: 909 ms`).
  - **Sustained peak load:** Processed `1,159+` aggregated requests across `GET /`, `GET /health`, and `POST /place-order` (confirming real database-persisted orders up to Order `#79+` through `order-service` -> `catalog-service` -> `postgres-service`).
  - **Prometheus Targets Verified:** All `4/4` microservice targets (`2` `frontend-ui` pods, `1` `order-service` pod, `1` `catalog-service` pod) and `kubernetes-cadvisor` (`1/1`) reported `UP`.

### 8.2 Fault Tolerance & Pod Recovery
- Simulated unexpected pod termination by deleting an active `frontend-ui` pod:
  ```text
  kubectl delete pod frontend-ui-7f445cd9-cplb4 -n cloudmart
  ```
- **Observed Recovery:**
  - Kubernetes ReplicaSet immediately scheduled replacement pod `frontend-ui-7f445cd9-m2hkx` (`0/1 Running` within `3s`) while sibling pod `frontend-ui-7f445cd9-w65z7` (`1/1 Running`) continued serving traffic.
  - Health check during recovery returned **`HTTP 200`** (zero downtime), and `kubectl rollout status deployment/frontend-ui -n cloudmart` completed cleanly.

### 8.3 Rolling Update (`v1.0` -> `v2.0`)
- Triggered a rolling update on `frontend-ui` (`APP_VERSION=v1.0` -> `v2.0`) with `maxSurge: 1, maxUnavailable: 0`:
  ```text
  kubectl set env deployment/frontend-ui APP_VERSION=v2.0 -n cloudmart
  ```
- **Observed Result:**
  - `kubectl rollout status deployment/frontend-ui -n cloudmart` reported `deployment "frontend-ui" successfully rolled out`.
  - `/health` returned `{"service":"frontend-ui","status":"healthy","version":"v2.0"}` with zero downtime.

---

## 9. Analysis of Identified Problems & Corrective Actions

| Problem Identified | Root Cause | Corrective Action | Impact on Performance |
| :--- | :--- | :--- | :--- |
| Jenkins failed to start on EC2 (`exit-code`) | Jenkins 2.580.3 requires Java 21+, while `openjdk-17-jre` was installed initially | Installed `openjdk-21-jre` and removed Java 17; updated `scripts/setup-ec2.sh` | Jenkins service started cleanly and stayed stable |
| Build `#1` failed in Stage 3 (`ImportError` in `pytest`) | `pytest` CLI did not add `/app` to `sys.path` | Changed Stage 3 command to `python -m pytest` | All unit tests across 3 services passed cleanly |
| Build `#2` failed in Stage 6 (`Bad substitution`) | Jenkins `sh` uses `/bin/sh` (`dash`), which rejects `${params.DOCKERHUB_USER}` | Exported `DOCKERHUB_USER` in `Jenkinsfile` `environment {}` block | Stage 6 rendered all K8s manifests and deployed cleanly |
| HPA CPU metrics unavailable without `metrics-server` | Minikube disables `metrics-server` by default | Enabled `minikube addons enable metrics-server` and set CPU `requests`/`limits` | HPA tracked pod CPU% accurately for scaling |
| Potential 502 errors during rolling updates | Traffic routed to new pods before Gunicorn booted | Added HTTP `readinessProbe`/`livenessProbe` on `/health` + `maxUnavailable: 0` | Zero dropped requests during pod deletion & rolling updates |

---

## 10. Repository & DockerHub References

- **GitHub Repository:** https://github.com/AbdulMuqeetAbbasi/csc418-devops-project
- **DockerHub Images:**
  - `docker.io/abdulmuqeet2004/cloudmart-frontend-ui`
  - `docker.io/abdulmuqeet2004/cloudmart-catalog-service`
  - `docker.io/abdulmuqeet2004/cloudmart-order-service`
