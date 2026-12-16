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
                    docker run --rm ${CATALOG_IMAGE}:${IMAGE_TAG} pytest -v --junitxml=/tmp/catalog-unit.xml || exit 1
                    docker run --rm -v "$(pwd)/reports/unit:/reports" ${CATALOG_IMAGE}:${IMAGE_TAG} pytest -v --junitxml=/reports/catalog-unit.xml
                    docker run --rm -v "$(pwd)/reports/unit:/reports" ${ORDER_IMAGE}:${IMAGE_TAG} pytest -v --junitxml=/reports/order-unit.xml
                    docker run --rm -v "$(pwd)/reports/unit:/reports" ${FRONTEND_IMAGE}:${IMAGE_TAG} pytest -v --junitxml=/reports/frontend-unit.xml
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

                    # Wait for frontend-ui to become healthy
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
                        sed -e "s|DOCKERHUB_USER_PLACEHOLDER|${params.DOCKERHUB_USER}|g" \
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
