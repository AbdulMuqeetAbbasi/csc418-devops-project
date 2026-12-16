#!/usr/bin/env bash
set -euo pipefail

MINIKUBE_IP=$(minikube ip)
APP_URL="http://${MINIKUBE_IP}:30080"

echo "=== 1. Fault Tolerance & Pod Recovery Test ==="
POD_TO_DELETE=$(kubectl get pods -n cloudmart -l app=frontend-ui -o jsonpath='{.items[0].metadata.name}')
echo "Deleting pod: ${POD_TO_DELETE}"
kubectl delete pod "${POD_TO_DELETE}" -n cloudmart --wait=false
sleep 3
kubectl get pods -n cloudmart -l app=frontend-ui
curl -s -o /dev/null -w "App HTTP Status during recovery: %{http_code}\n" "${APP_URL}/health"
kubectl rollout status deployment/frontend-ui -n cloudmart --timeout=60s

echo ""
echo "=== 2. Rolling Update Test (v1.0 -> v2.0) ==="
kubectl set env deployment/frontend-ui APP_VERSION=v2.0 -n cloudmart
kubectl rollout status deployment/frontend-ui -n cloudmart --timeout=90s
curl -s "${APP_URL}/health"
echo ""

echo ""
echo "=== 3. HPA & Load Test (Locust headless 60s) ==="
echo "Initial HPA state:"
kubectl get hpa -n cloudmart
if command -v locust >/dev/null 2>&1; then
  locust -f load-tests/locustfile.py --headless -u 50 -r 10 -t 60s --host "${APP_URL}"
else
  echo "Locust not installed globally; install with: pip install -r load-tests/requirements.txt"
fi
echo "Post-load HPA state:"
kubectl get hpa -n cloudmart
kubectl get pods -n cloudmart
