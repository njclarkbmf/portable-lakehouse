# Deployment Guide

The same container image built from [Dockerfile](../Dockerfile) deploys across every environment. Only environment variables change.

## 1. Laptop (Default)

- Catalog: `DUCKLAKE_ATTACH=ducklake:metadata.ducklake`
- Storage: `DUCKLAKE_DATA_PATH=data/lake/`
- Compute: Local Python virtualenv running embedded DuckDB

```bash
make install
make doctor
make ingest && make dbt-build
```

## 2. Single-Server On-Premise

Run PostgreSQL 16 and MinIO via Docker Compose, then execute pipeline steps from the application container or a systemd timer/cron job:

```bash
docker compose up -d
docker build -t portable-lakehouse:0.1.0 .
docker run --rm --network host \
  -e DUCKLAKE_ATTACH="ducklake:postgres:dbname=ducklake host=127.0.0.1 port=5432 user=ducklake password=ducklake" \
  -e DUCKLAKE_METADATA="ducklake:postgres:dbname=ducklake host=127.0.0.1 port=5432 user=ducklake password=ducklake" \
  -e DUCKLAKE_DATA_PATH="s3://lakehouse/data/" \
  -e DBT_TARGET="prod" \
  -e AWS_ACCESS_KEY_ID="minioadmin" \
  -e AWS_SECRET_ACCESS_KEY="minioadmin" \
  -e AWS_ENDPOINT_URL="127.0.0.1:9000" \
  -e AWS_REGION="us-east-1" \
  -e S3_URL_STYLE="path" \
  -e S3_USE_SSL="false" \
  portable-lakehouse:0.1.0 doctor
```

For NFS/block storage instead of MinIO, mount the volume inside the container and set `DUCKLAKE_DATA_PATH=/mnt/lakehouse/data/`.

## 3. Kubernetes On-Premise

Deploy PostgreSQL (e.g., via CloudNativePG or managed appliance) and MinIO/Ceph S3 internally. Run Dagster or Kubernetes `CronJob` pods using the skeleton below.

## 4. Cloud Kubernetes (EKS / AKS / GKE)

- **Catalog**: Managed PostgreSQL with TLS (`sslmode=require`) and automated backups.
- **Storage**: AWS S3 (`s3://...`), Google Cloud Storage (`gs://...`), or Azure Blob (`abfss://...`).
- **Auth**: Use IAM Roles for Service Accounts (IRSA), Workload Identity, or External Secrets Operator instead of static keys.

### Sample Kubernetes ConfigMap + Deployment Skeleton

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: portable-lakehouse-config
  namespace: data-platform
data:
  DUCKLAKE_DATA_PATH: "s3://my-org-lakehouse-prod/lake/"
  DBT_TARGET: "prod"
  AWS_REGION: "us-west-2"
  S3_URL_STYLE: "vhost"
  S3_USE_SSL: "true"
  DAGSTER_DUCKDB_DATABASE: ":memory:"
  PORTABLE_LAKEHOUSE_LOG_LEVEL: "INFO"
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: portable-lakehouse-worker
  namespace: data-platform
spec:
  replicas: 1
  selector:
    matchLabels:
      app: portable-lakehouse-worker
  template:
    metadata:
      labels:
        app: portable-lakehouse-worker
    spec:
      serviceAccountName: lakehouse-workload-identity
      containers:
        - name: lakehouse
          image: ghcr.io/acme-data/portable-lakehouse:0.1.0
          args: ["ingest"]
          envFrom:
            - configMapRef:
                name: portable-lakehouse-config
          env:
            - name: DUCKLAKE_ATTACH
              valueFrom:
                secretKeyRef:
                  name: portable-lakehouse-secrets
                  key: ducklake-attach
            - name: DUCKLAKE_METADATA
              valueFrom:
                secretKeyRef:
                  name: portable-lakehouse-secrets
                  key: ducklake-attach
          resources:
            requests:
              cpu: "2"
              memory: "4Gi"
            limits:
              cpu: "4"
              memory: "8Gi"
```

Replace `replicas` / `args` with your Dagster webserver, daemon, or `CronJob` command for scheduled execution.
