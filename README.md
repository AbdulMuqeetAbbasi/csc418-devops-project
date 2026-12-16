# CloudMart — CSC418 DevOps Lab Project

**Student:** Abdul Muqeet (`FA23-BCT-001`)  
**Course:** CSC418 – DevOps for Cloud Computing (COMSATS University, Islamabad)

## Project Structure
```text
csc418-devops-project/
├── db/init.sql                              # PostgreSQL schema & seed data
├── services/
│   ├── catalog-service/                     # Inventory microservice (Flask + /metrics + pytest)
│   ├── order-service/                       # Orders microservice (calls catalog-service + /metrics + pytest)
│   └── frontend-ui/                         # Web UI microservice (Flask + templates + /metrics + pytest)
├── tests/functional/test_e2e_selenium.py    # Selenium WebDriver E2E tests + failure screenshots
├── k8s/                                     # Namespace, PV/PVC, Deployments, Services, HPA
├── monitoring/                              # Prometheus & Grafana K8s manifests + dashboard JSON
├── load-tests/locustfile.py                 # Locust load generator
├── scripts/
│   ├── setup-ec2.sh                         # Ubuntu EC2 bootstrap (Docker, Minikube, Jenkins, Chrome)
│   └── verify-resilience-and-scaling.sh     # Pod recovery, rolling update, and HPA load test script
├── docker-compose.yml                       # Local/Stage-5 functional test stack
├── Jenkinsfile                              # 8-stage CI/CD pipeline
└── REPORT.md                                # Technical submission report template
```

## Quick Start (Ubuntu EC2 / Linux)
1. Run `bash scripts/setup-ec2.sh` to install Docker, `kubectl`, Minikube, Chrome, and Jenkins.
2. Start Minikube and enable metrics-server:
   ```bash
   minikube start --driver=docker --cpus=2 --memory=4096
   minikube addons enable metrics-server
   ```
3. Push this repository to GitHub and configure a GitHub Webhook pointing to `http://<EC2-IP>:8080/github-webhook/`.
4. Add DockerHub credentials in Jenkins with ID `dockerhub-creds` and create a Pipeline job pointing to `Jenkinsfile`.
5. After deployment, run `bash scripts/verify-resilience-and-scaling.sh` and import `monitoring/grafana-dashboard.json` into Grafana (`http://<MINIKUBE-IP>:30300`, `admin`/`admin`).
