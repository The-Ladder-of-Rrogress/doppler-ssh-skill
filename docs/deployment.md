# Doppler SSH Skill Deployment Guide

Complete deployment guide for Docker, systemd, and standalone setups.

## Table of Contents

- [Prerequisites](#prerequisites)
- [Installation](#installation)
- [Standalone Deployment](#standalone-deployment)
- [Docker Deployment](#docker-deployment)
- [Systemd Deployment](#systemd-deployment)
- [Configuration](#configuration)
- [Health Checks](#health-checks)
- [Backup and Restore](#backup-and-restore)
- [Monitoring](#monitoring)
- [Troubleshooting](#troubleshooting)

---

## Prerequisites

### System Requirements

| Requirement | Minimum | Recommended |
|-------------|---------|------------|
| CPU | 1 core | 2 cores |
| RAM | 512 MB | 1 GB |
| Disk | 1 GB | 5 GB |
| Python | 3.9+ | 3.11+ |

### Required Services

- Doppler CLI installed
- SSH access configured
- Network connectivity to Doppler API

### Install Dependencies

```bash
# Ubuntu/Debian
apt update
apt install -y python3 python3-pip openssh-client

# RHEL/CentOS
yum install -y python3 python3-pip openssh-clients

# macOS
brew install python3 doppler-cli
```

---

## Installation

### From PyPI

```bash
pip install doppler-ssh-skill
```

### From Source

```bash
git clone https://github.com/example/doppler-ssh-skill.git
cd doppler-ssh-skill
pip install -e .
```

### Install CLI

```bash
# Verify installation
doppler-ssh-skill --version

# Show help
doppler-ssh-skill --help
```

---

## Standalone Deployment

### Basic Setup

1. Create application directory:

```bash
sudo mkdir -p /opt/doppler-ssh
cd /opt/doppler-shell
```

2. Create configuration:

```yaml
# config.yaml
doppler:
  enabled: true
  mode: mount
  project: ssh-mcp-server
  config: prod
  mount_path: /run/secrets/ssh
  mount_max_reads: 1
  timeout: 30
  cache_ttl: 300
```

3. Set token:

```bash
export DOPPLER_TOKEN="dp.st.xxx"
```

4. Run application:

```bash
python -m doppler_ssh --config config.yaml
```

### Production Setup

1. Create service user:

```bash
sudo useradd -r -s /bin/false doppler-ssh
sudo chown -R doppler-ssh:doppler-ssh /opt/doppler-ssh
```

2. Set permissions:

```bash
chmod 700 /opt/doppler-ssh
chmod 600 /opt/doppler-ssh/config.yaml
```

3. Test run:

```bash
sudo -u doppler-ssh python -m doppler_ssh --validate
```

---

## Docker Deployment

### Dockerfile

```dockerfile
FROM python:3.11-slim

LABEL maintainer="your-email@example.com"

ENV PYTHONUNBUFFERED=1 \
    DOPPLER_TOKEN=${DOPPLER_TOKEN}

RUN apt-get update && apt-get install -y --no-install-recommends \
    openssh-client \
    doppler-cli \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN useradd -r -s /bin/false appuser && \
    chown -R appuser:appuser /app

USER appuser

CMD ["python", "-m", "doppler_ssh"]
```

### Build Image

```bash
docker build -t doppler-ssh-skill:latest .
```

### Run Container

```bash
docker run -d \
  --name doppler-ssh \
  -e DOPPLER_TOKEN="dp.st.xxx" \
  -e DOPPLER_PROJECT="ssh-mcp-server" \
  -e DOPPLER_CONFIG="prod" \
  -v /run/secrets/ssh:/run/secrets/ssh \
  doppler-ssh-skill:latest
```

### Docker Compose

```yaml
version: '3.8'

services:
  doppler-ssh:
    build: .
    image: doppler-ssh:latest
    container_name: doppler-ssh
    environment:
      - DOPPLER_TOKEN=${DOPPLER_TOKEN}
      - DOPPLER_PROJECT=ssh-mcp-server
      - DOPPLER_CONFIG=prod
    volumes:
      - secrets:/run/secrets/ssh
      - ./config.yaml:/app/config.yaml:ro
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "python", "-m", "doppler_ssh", "--validate"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 10s

volumes:
  secrets:
```

```bash
# Start
docker-compose up -d

# View logs
docker-compose logs -f

# Stop
docker-compose down
```

### Production Docker

```bash
# Create network
docker network create doppler-net

# Run with logging
docker run -d \
  --network doppler-net \
  --log-driver json-file \
  --log-opt max-size=10m \
  --log-opt max-file=3 \
  --name doppler-ssh \
  -e DOPPLER_TOKEN="dp.st.xxx" \
  -e DOPPLER_PROJECT="ssh-mcp-server" \
  doppler-ssh:latest
```

---

## Systemd Deployment

### Create Service File

```ini
[Unit]
Description=Doppler SSH Skill Service
After=network.target doppler.service
Requires=doppler.service

[Service]
Type=simple
User=doppler-ssh
Group=doppler-ssh
WorkingDirectory=/opt/doppler-ssh

Environment=DOPPLER_TOKEN=dp.st.xxx
Environment=DOPPLER_PROJECT=ssh-mcp-server
Environment=DOPPLER_CONFIG=prod

ExecStart=/usr/bin/python3 -m doppler_ssh --config /opt/doppler-ssh/config.yaml

Restart=on-failure
RestartSec=10

StandardOutput=journal
StandardError=journal
SyslogIdentifier=doppler-ssh

# Security hardening
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
ReadWritePaths=/opt/doppler-ssh /run/secrets

[Install]
WantedBy=multi-user.target
```

### Install Service

```bash
# Copy service file
sudo cp doppler-ssh.service /etc/systemd/system/

# Reload systemd
sudo systemctl daemon-reload

# Start service
sudo systemctl start doppler-ssh

# Enable on boot
sudo systemctl enable doppler-ssh

# Check status
sudo systemctl status doppler-ssh
```

### Service Management

```bash
# Start
sudo systemctl start doppler-ssh

# Stop
sudo systemctl stop doppler-ssh

# Restart
sudo systemctl restart doppler-ssh

# View logs
journalctl -u doppler-ssh -f

# View recent logs
journalctl -u doppler-ssh --since "1 hour ago"
```

### Socket Activation (Optional)

```ini
[Unit]
Description=Doppler SSH Skill Socket

[Socket]
ListenStream=/run/doppler-ssh.sock
SocketMode=0600

[Install]
WantedBy=sockets.target
```

---

## Configuration

### Environment Variables

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `DOPPLER_TOKEN` | Yes | - | Service Token |
| `DOPPLER_PROJECT` | No | - | Default project |
| `DOPPLER_CONFIG` | No | dev | Default config |
| `DOPPLER_API_HOST` | No | api.doppler.com | API host |
| `DOPPLER_TIMEOUT` | No | 30 | API timeout |
| `DOPPLER_CACHE_TTL` | No | 300 | Cache TTL |

### YAML Configuration

```yaml
doppler:
  enabled: true
  mode: mount
  project: ssh-mcp-server
  config: prod
  mount_path: /run/secrets/ssh
  mount_max_reads: 1
  api_host: https://api.doppler.com
  timeout: 30
  cache_ttl: 300

logging:
  level: INFO
  format: json

security:
  validate_tokens: true
  log_access: true
```

---

## Health Checks

### Built-in Validation

```bash
# Validate configuration
python -m doppler_ssh --validate

# Check token
python -m doppler_ssh --check-token

# Test connection
python -m doppler_ssh --test-connection
```

### Health Check Script

```bash
#!/bin/bash
# healthcheck.sh

TOKEN=${DOPPLER_TOKEN:-$(cat /run/secrets/doppler-token)}

if python -m doppler_ssh --validate --token "$TOKEN"; then
    exit 0
else
    exit 1
fi
```

### Docker Health Check

```yaml
healthcheck:
  test: ["CMD", "python", "-m", "doppler_ssh", "--validate"]
  interval: 30s
  timeout: 10s
  retries: 3
  start_period: 30s
```

---

## Backup and Restore

### Backup

```bash
#!/bin/bash
# backup.sh

BACKUP_DIR="/backup/doppler-ssh"
DATE=$(date +%Y%m%d)

mkdir -p "$BACKUP_DIR"

# Backup config
cp /opt/doppler-ssh/config.yaml "$BACKUP_DIR/config-$DATE.yaml"

# Backup secrets (encrypted)
gpg --encrypt --recipient backup@example.com \
    /opt/doppler-ssh/secrets.yaml \
    "$BACKUP_DIR/secrets-$DATE.gpg"

# Backup SSH keys
tar -czf "$BACKUP_DIR/keys-$DATE.tar.gz" \
    -C /home/doppler-ssh .ssh/

echo "Backup complete: $BACKUP_DIR"
```

### Restore

```bash
#!/bin/bash
# restore.sh

BACKUP_DIR="/backup/doppler-ssh"
DATE=$1

if [ -z "$DATE" ]; then
    echo "Usage: $0 <YYYYMMDD>"
    exit 1
fi

# Stop service
systemctl stop doppler-ssh

# Restore config
cp "$BACKUP_DIR/config-$DATE.yaml" /opt/doppler-ssh/config.yaml

# Restore secrets
gpg --decrypt "$BACKUP_DIR/secrets-$DATE.gpg" | \
    tee /opt/doppler-ssh/secrets.yaml

# Restore keys
tar -xzf "$BACKUP_DIR/keys-$DATE.tar.gz" \
    -C /home/doppler-ssh

# Fix permissions
chown -R doppler-ssh:doppler-ssh /opt/doppler-ssh
chmod 600 /opt/doppler-ssh/config.yaml

# Restart service
systemctl start doppler-ssh

echo "Restore complete"
```

---

## Monitoring

### Metrics

```python
# metrics.py
from prometheus_client import Counter, Gauge, start_http_server

secrets_accessed = Counter('doppler_secrets_accessed_total', 'Total secrets accessed')
cache_entries = Gauge('doppler_cache_entries', 'Active cache entries')
api_errors = Counter('doppler_api_errors_total', 'Total API errors')

start_http_server(9090)
```

### Logging

```yaml
# config.yaml
logging:
  level: INFO
  format: json
  handlers:
    - type: syslog
      address: /dev/log
    - type: file
      path: /var/log/doppler-ssh.log
      rotation: daily
      retention: 30
```

### Alerting

```yaml
# alerts.yaml
alerts:
  - name: high_error_rate
    expr: rate(doppler_api_errors[5m]) > 0.1
    severity: critical
  
  - name: cache_empty
    expr: doppler_cache_entries == 0
    severity: warning
```

---

## Troubleshooting

### Service Won't Start

```bash
# Check logs
journalctl -u doppler-ssh -n 100

# Check token
echo $DOPPLER_TOKEN

# Validate manually
python -m doppler_ssh --validate --token "$DOPPLER_TOKEN"
```

### Connection Issues

```bash
# Test connectivity
curl -H "Authorization: Bearer $DOPPLER_TOKEN" \
    https://api.doppler.com/v3/projects

# Check DNS
nslookup api.doppler.com
```

### Permission Errors

```bash
# Check file permissions
ls -la /opt/doppler-ssh

# Fix permissions
chown -R doppler-ssh:doppler-ssh /opt/doppler-ssh
chmod 600 /opt/doppler-ssh/config.yaml
```

### Performance Issues

```bash
# Check CPU
top -u doppler-ssh

# Check memory
ps aux -u doppler-ssh

# Check disk
df -h /opt/doppler-ssh
```

---

## Upgrade

### Standard Upgrade

```bash
# Backup first
./backup.sh

# Upgrade package
pip install --upgrade doppler-ssh-skill

# Restart service
sudo systemctl restart doppler-ssh

# Verify
python -m doppler_ssh --version
```

### Docker Upgrade

```bash
# Pull new image
docker pull doppler-ssh:latest

# Recreate container
docker-compose up -d --force-recreate

# Verify
docker exec doppler-ssh python -m doppler_ssh --version
```

---

## Uninstall

### Standalone

```bash
# Stop service
sudo systemctl stop doppler-ssh
sudo systemctl disable doppelr-ssh

# Remove files
sudo rm -rf /opt/doppler-ssh

# Remove user
sudo userdel doppler-ssh
```

### Docker

```bash
# Stop and remove
docker-compose down

# Remove images
docker rmi doppler-ssh:latest
```

### Systemd

```bash
# Remove service
sudo systemctl stop doppler-ssh
sudo systemctl disable doppler-ssh
sudo rm /etc/systemd/system/doppler-ssh.service
sudo systemctl daemon-reload
```