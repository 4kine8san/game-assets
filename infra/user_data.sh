#!/bin/bash
# EC2 初回起動時に Docker と docker compose を準備する(Amazon Linux 2023)
set -euxo pipefail

dnf update -y
dnf install -y docker git

systemctl enable --now docker

# ec2-user が sudo なしで docker を使えるようにする
usermod -aG docker ec2-user

# docker compose v2 プラグインを導入
mkdir -p /usr/local/lib/docker/cli-plugins
COMPOSE_VERSION="v2.32.4"
curl -SL "https://github.com/docker/compose/releases/download/${COMPOSE_VERSION}/docker-compose-linux-x86_64" \
  -o /usr/local/lib/docker/cli-plugins/docker-compose
chmod +x /usr/local/lib/docker/cli-plugins/docker-compose

# アプリ配置用ディレクトリ
mkdir -p /opt/game-assets
chown ec2-user:ec2-user /opt/game-assets