#!/usr/bin/env bash
set -euo pipefail

# Bootstrap Ubuntu 22.04/24.04 EC2 instance for CSC418 Lab Project
# Installs: Docker, kubectl, Minikube, Jenkins, Python3, Locust, Google Chrome

sudo apt-get update -y
sudo apt-get install -y ca-certificates curl gnupg lsb-release git python3 python3-pip python3-venv fontconfig openjdk-17-jre unzip

# 1. Docker
if ! command -v docker >/dev/null 2>&1; then
  curl -fsSL https://get.docker.com | sudo sh
  sudo usermod -aG docker "$USER"
fi

# 2. kubectl
if ! command -v kubectl >/dev/null 2>&1; then
  KUBECTL_VER=$(curl -L -s https://dl.k8s.io/release/stable.txt)
  curl -LO "https://dl.k8s.io/release/${KUBECTL_VER}/bin/linux/amd64/kubectl"
  sudo install -o root -g root -m 0755 kubectl /usr/local/bin/kubectl
  rm -f kubectl
fi

# 3. Minikube
if ! command -v minikube >/dev/null 2>&1; then
  curl -LO https://storage.googleapis.com/minikube/releases/latest/minikube-linux-amd64
  sudo install minikube-linux-amd64 /usr/local/bin/minikube
  rm -f minikube-linux-amd64
fi

# 4. Google Chrome (for headless Selenium)
if ! command -v google-chrome >/dev/null 2>&1; then
  curl -LO https://dl.google.com/linux/direct/google-chrome-stable_current_amd64.deb
  sudo apt-get install -y ./google-chrome-stable_current_amd64.deb
  rm -f google-chrome-stable_current_amd64.deb
fi

# 5. Jenkins
if ! systemctl is-active --quiet jenkins; then
  sudo wget -O /usr/share/keyrings/jenkins-keyring.asc https://pkg.jenkins.io/debian-stable/jenkins.io-2023.key
  echo "deb [signed-by=/usr/share/keyrings/jenkins-keyring.asc] https://pkg.jenkins.io/debian-stable binary/" | sudo tee /etc/apt/sources.list.d/jenkins.list > /dev/null
  sudo apt-get update -y
  sudo apt-get install -y jenkins
  sudo usermod -aG docker jenkins
  sudo systemctl enable --now jenkins
fi

echo "=== Bootstrap complete ==="
echo "Next steps:"
echo "1. Re-login (or run: newgrp docker) so Docker group permissions apply."
echo "2. Start Minikube: minikube start --driver=docker --cpus=2 --memory=4096"
echo "3. Enable metrics-server: minikube addons enable metrics-server"
echo "4. Copy ~/.kube and ~/.minikube to /var/lib/jenkins/ (or run Jenkins agent as $USER)."
echo "5. Get Jenkins initial admin password: sudo cat /var/lib/jenkins/secrets/initialAdminPassword"
