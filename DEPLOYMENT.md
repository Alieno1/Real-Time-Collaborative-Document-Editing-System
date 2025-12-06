# Deployment Guide

## Production Deployment Checklist

### Pre-Deployment

- [ ] Review security section in README.md
- [ ] Configure environment variables in `.env`
- [ ] Set up SSL/TLS certificates
- [ ] Configure Redis for persistence
- [ ] Set up monitoring and logging
- [ ] Plan backup strategy

---

## Deployment Scenarios

### 1. Docker Compose (Development/Staging)

**Best for**: Testing, staging, small deployments

```bash
# Clone repository
git clone <repo-url>
cd videosdk_autorelay

# Build images
docker-compose build

# Start services
docker-compose up -d

# Verify
docker-compose ps
docker-compose logs backend-1
```

**Access**:
- UI: http://localhost
- Metrics: http://localhost/metrics
- Health: http://localhost/health

### 2. Docker Compose with SSL

**Best for**: Production-like staging environment

```bash
# Generate self-signed certificate
openssl req -x509 -newkey rsa:4096 -nodes \
  -out cert.pem -keyout key.pem -days 365

# Update docker-compose.yml
# Add volumes for certificates
volumes:
  - ./cert.pem:/etc/nginx/certs/cert.pem
  - ./key.pem:/etc/nginx/certs/key.pem

# Update nginx.conf
listen 443 ssl;
ssl_certificate /etc/nginx/certs/cert.pem;
ssl_certificate_key /etc/nginx/certs/key.pem;

# Restart
docker-compose up -d
```

### 3. AWS EC2 Deployment

**Best for**: Cloud production deployment

#### Setup Instructions

```bash
# 1. Launch EC2 instances
# - AMI: Ubuntu 22.04
# - Instance type: t3.medium or larger
# - Security group: Allow ports 80, 443, 6379

# 2. SSH into instance
ssh -i key.pem ubuntu@<instance-ip>

# 3. Install Docker
sudo apt update
sudo apt install docker.io docker-compose -y
sudo usermod -aG docker ubuntu

# 4. Clone repository
git clone <repo-url>
cd videosdk_autorelay

# 5. Configure for production
cp .env.example .env
# Edit .env with production settings

# 6. Configure SSL
# Option A: Use Let's Encrypt
sudo apt install certbot python3-certbot-nginx -y
sudo certbot certonly -d yourdomain.com

# Option B: Import certificate
scp cert.pem ubuntu@<instance-ip>:~/
scp key.pem ubuntu@<instance-ip>:~/

# 7. Start services
docker-compose up -d

# 8. Verify
curl http://localhost/health
```

#### AWS-Specific Optimizations

```yaml
# docker-compose.yml additions
services:
  backend-1:
    deploy:
      resources:
        limits:
          cpus: '1'
          memory: 1G
        reservations:
          cpus: '0.5'
          memory: 512M
```

### 4. AWS ECS (Elastic Container Service)

**Best for**: Highly scalable, managed container service

#### Task Definition

```json
{
  "family": "collab-service",
  "containerDefinitions": [
    {
      "name": "backend",
      "image": "123456789.dkr.ecr.us-east-1.amazonaws.com/collab:latest",
      "portMappings": [
        {
          "containerPort": 8000,
          "hostPort": 8000,
          "protocol": "tcp"
        }
      ],
      "environment": [
        {
          "name": "REDIS_URL",
          "value": "redis://redis-cluster.internal:6379"
        }
      ],
      "logConfiguration": {
        "logDriver": "awslogs",
        "options": {
          "awslogs-group": "/ecs/collab-service",
          "awslogs-region": "us-east-1",
          "awslogs-stream-prefix": "ecs"
        }
      },
      "healthCheck": {
        "command": ["CMD-SHELL", "curl -f http://localhost:8000/health || exit 1"],
        "interval": 30,
        "timeout": 5,
        "retries": 3
      }
    }
  ],
  "requiresCompatibilities": ["EC2"],
  "cpu": "1024",
  "memory": "2048"
}
```

#### Deployment Script

```bash
#!/bin/bash
set -e

# Build and push image
aws ecr get-login-password --region us-east-1 | \
  docker login --username AWS --password-stdin 123456789.dkr.ecr.us-east-1.amazonaws.com

docker build -t collab:latest .
docker tag collab:latest 123456789.dkr.ecr.us-east-1.amazonaws.com/collab:latest
docker push 123456789.dkr.ecr.us-east-1.amazonaws.com/collab:latest

# Update service
aws ecs update-service \
  --cluster collab-cluster \
  --service collab-service \
  --force-new-deployment \
  --region us-east-1

echo "Deployment started..."
```

### 5. Kubernetes Deployment

**Best for**: Large-scale, cloud-native deployments

#### Deployment Manifest

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: collab-backend
  namespace: default
spec:
  replicas: 3
  selector:
    matchLabels:
      app: collab-backend
  template:
    metadata:
      labels:
        app: collab-backend
    spec:
      containers:
      - name: backend
        image: collab:latest
        ports:
        - containerPort: 8000
        env:
        - name: REDIS_URL
          valueFrom:
            configMapKeyRef:
              name: collab-config
              key: redis-url
        - name: INSTANCE_ID
          valueFrom:
            fieldRef:
              fieldPath: metadata.name
        resources:
          requests:
            memory: "512Mi"
            cpu: "250m"
          limits:
            memory: "1Gi"
            cpu: "1000m"
        livenessProbe:
          httpGet:
            path: /health
            port: 8000
          initialDelaySeconds: 10
          periodSeconds: 10
        readinessProbe:
          httpGet:
            path: /health
            port: 8000
          initialDelaySeconds: 5
          periodSeconds: 5

---
apiVersion: v1
kind: Service
metadata:
  name: collab-service
spec:
  selector:
    app: collab-backend
  ports:
  - name: http
    port: 8000
    targetPort: 8000
  type: LoadBalancer

---
apiVersion: v1
kind: ConfigMap
metadata:
  name: collab-config
data:
  redis-url: redis://redis:6379

---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: redis
spec:
  serviceName: redis
  replicas: 1
  selector:
    matchLabels:
      app: redis
  template:
    metadata:
      labels:
        app: redis
    spec:
      containers:
      - name: redis
        image: redis:7-alpine
        ports:
        - containerPort: 6379
        volumeMounts:
        - name: redis-storage
          mountPath: /data
  volumeClaimTemplates:
  - metadata:
      name: redis-storage
    spec:
      accessModes: [ "ReadWriteOnce" ]
      resources:
        requests:
          storage: 10Gi
```

#### Deploy to Kubernetes

```bash
# Install kubectl
curl -LO "https://dl.k8s.io/release/$(curl -L -s https://dl.k8s.io/release/stable.txt)/bin/linux/amd64/kubectl"
chmod +x kubectl
sudo mv kubectl /usr/local/bin/

# Apply manifests
kubectl apply -f deployment.yaml

# Monitor
kubectl get pods -w
kubectl logs -f deployment/collab-backend

# Scale up
kubectl scale deployment collab-backend --replicas=5

# Check service
kubectl get svc collab-service
```

---

## Environment Configuration

### Production `.env`

```env
# Backend
INSTANCE_ID=prod-backend-1
HOST=0.0.0.0
PORT=8000
DEBUG=False

# Redis
REDIS_URL=redis://redis-prod.internal:6379
REDIS_CONNECTION_POOL_MAX_SIZE=20

# Room Settings
MAX_CLIENTS_PER_ROOM=2
ROOM_STATE_PERSIST_INTERVAL=10

# Logging
LOG_LEVEL=WARNING

# Security
ALLOWED_ORIGINS=["https://yourdomain.com", "https://api.yourdomain.com"]
```

---

## Monitoring Setup

### Prometheus Metrics (Optional Enhancement)

```python
# Add to main.py
from prometheus_client import Counter, Gauge, Histogram
import time

# Metrics
client_connections = Gauge('collab_client_connections', 'Active client connections')
room_count = Gauge('collab_active_rooms', 'Active rooms')
updates_total = Counter('collab_updates_total', 'Total updates')
update_latency = Histogram('collab_update_latency_seconds', 'Update latency')

@app.get("/prometheus")
async def prometheus_metrics():
    from prometheus_client import generate_latest
    return generate_latest()
```

### Health Checks

```yaml
# Kubernetes liveness probe
livenessProbe:
  httpGet:
    path: /health
    port: 8000
  initialDelaySeconds: 10
  periodSeconds: 10
  failureThreshold: 3

# Docker healthcheck
healthcheck:
  test: ["CMD", "curl", "-f", "http://localhost:8000/health"]
  interval: 30s
  timeout: 10s
  retries: 3
  start_period: 40s
```

---

## Backup and Recovery

### Redis Backup Strategy

```bash
# Manual backup
docker exec redis redis-cli BGSAVE

# Automated backup (cron)
0 2 * * * docker exec redis redis-cli BGSAVE > /var/log/redis-backup.log

# Backup to S3
0 3 * * * aws s3 cp /var/lib/redis/dump.rdb s3://bucket/redis-backup/
```

### Recovery Procedure

```bash
# 1. Stop application
docker-compose down

# 2. Restore Redis backup
docker cp dump.rdb redis:/data/

# 3. Restart
docker-compose up -d

# 4. Verify
docker-compose logs redis
```

---

## Load Testing

### Generate Load (Locust)

```python
from locust import HttpUser, task, between
import asyncio

class CollabUser(HttpUser):
    wait_time = between(1, 5)
    
    @task
    def create_room(self):
        room_id = f"room-{random.randint(1, 100)}"
        # WebSocket connection in practice
```

### Run Load Test

```bash
locust -f locustfile.py -u 100 -r 10 -t 5m http://localhost
```

---

## Troubleshooting Deployments

### Issue: High Memory Usage

```
Symptoms: OOM kills, slow performance

Investigation:
docker stats

Solution:
1. Reduce ROOM_STATE_PERSIST_INTERVAL
2. Implement periodic cleanup
3. Scale horizontally (more instances)
```

### Issue: WebSocket Connections Timeout

```
Symptoms: Clients disconnect after inactivity

Solution:
# Add heartbeat to main.py
async def send_heartbeat():
    while True:
        await asyncio.sleep(30)
        # Ping all clients
```

### Issue: Redis Connection Pool Exhausted

```
Error: "Connection pool is exhausted"

Solution:
# Increase pool size in .env
REDIS_CONNECTION_POOL_MAX_SIZE=50

# Or limit clients per instance
MAX_CLIENTS_PER_INSTANCE=1000
```

---

## Performance Tuning

### OS-Level Optimizations

```bash
# Increase file descriptors
ulimit -n 65536

# Tune TCP parameters
sysctl -w net.core.somaxconn=65535
sysctl -w net.ipv4.tcp_max_syn_backlog=65535

# Persistent settings
echo "* soft nofile 65535" >> /etc/security/limits.conf
echo "* hard nofile 65535" >> /etc/security/limits.conf
```

### Docker Optimization

```yaml
services:
  backend:
    deploy:
      resources:
        limits:
          cpus: '2'
          memory: 2G
    # Use host network (lower latency)
    network_mode: host
```

---

## Upgrade Strategy

### Blue-Green Deployment

```bash
# Current: Blue (v1.0)
# New: Green (v1.1)

# 1. Deploy green alongside blue
docker-compose -f docker-compose.green.yml up -d

# 2. Run tests against green
curl http://localhost:8002/health

# 3. Switch traffic
# Update Nginx upstream to point to green

# 4. Monitor
# If issues, switch back to blue

# 5. Take down blue
docker-compose down
```

### Rolling Update (Kubernetes)

```yaml
spec:
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  
# K8s automatically:
# 1. Starts new pod
# 2. Waits for readiness
# 3. Routes traffic
# 4. Removes old pod
# 5. Repeats for next pod
```

---

## Security Hardening

### SSL/TLS Configuration

```nginx
ssl_protocols TLSv1.2 TLSv1.3;
ssl_ciphers HIGH:!aNULL:!MD5;
ssl_prefer_server_ciphers on;

# HSTS
add_header Strict-Transport-Security "max-age=31536000" always;

# CSP
add_header Content-Security-Policy "default-src 'self'" always;
```

### Rate Limiting

```python
from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address)

@app.websocket("/ws/{room_id}/{user_name}")
@limiter.limit("100/minute")
async def websocket_endpoint(...):
    pass
```

### Input Validation

```python
from pydantic import BaseModel, validator

class RoomJoinRequest(BaseModel):
    room_id: str
    user_name: str
    
    @validator('room_id')
    def validate_room_id(cls, v):
        if len(v) > 100:
            raise ValueError('Room ID too long')
        if not v.isalnum() and not '-_' in v:
            raise ValueError('Invalid room ID')
        return v
```

---

## Checklist: Production Readiness

- [ ] SSL/TLS certificates installed
- [ ] Redis persistence enabled
- [ ] Monitoring/alerting configured
- [ ] Backup strategy implemented
- [ ] Rate limiting enabled
- [ ] Input validation in place
- [ ] Logging configured
- [ ] Health checks working
- [ ] Load testing passed
- [ ] Disaster recovery plan documented
- [ ] Team trained on operations
- [ ] Runbook created for common issues
- [ ] Capacity planning completed
- [ ] Auto-scaling configured (if cloud)
- [ ] CORS properly configured
- [ ] Database backups automated
- [ ] Secrets management in place
- [ ] Security scan passed

---

**For questions or issues, see README.md or ARCHITECTURE.md**
