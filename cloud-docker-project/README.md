# Cloud Tasks – Scalable Multi-Tier App on Docker

A containerised task-management API demonstrating cloud architecture, horizontal scaling,
automation, network isolation and monitoring using **Docker Compose**.

## Architecture

```
Client ──► Nginx (load balancer, :8080)
              │ round-robin
              ▼
        API ×3 replicas (Flask + Gunicorn)  ──► Prometheus ──► Grafana (:3000)
              │                 │
              ▼                 ▼
        PostgreSQL (volume)   Redis cache (volume)
        └──── `data` network (internal, no internet access) ────┘
```

| Tier | Tech | Purpose |
|------|------|---------|
| Edge | Nginx | Load balancing, rate limiting, security headers |
| App | Flask/Gunicorn (3 replicas) | Stateless REST API |
| Cache | Redis | 30 s read cache, invalidated on write |
| Data | PostgreSQL 16 | Persistent storage |
| Observability | Prometheus + Grafana | Metrics from every replica |

## Quick start

```bash
cp .env.example .env      # set your own passwords
make up                   # build + start everything
curl localhost:8080/tasks
curl -X POST localhost:8080/tasks -H 'Content-Type: application/json' -d '{"title":"Write report"}'
make load                 # watch "instance" change = load balancing
make scale N=5            # scale to 5 replicas
```
Grafana: http://localhost:3000 (admin / `GRAFANA_PASSWORD`) → add Prometheus data source `http://prometheus:9090`.
Prometheus: http://localhost:9090 (try `sum(rate(api_requests_total[1m]))`).

## Mapping to the marking rubric

| Criterion | Where it is addressed |
|-----------|-----------------------|
| **Cloud Architecture** | 3-tier design (edge / app / data), diagram above, stateless API, separate cache and DB |
| **Cloud Technology Implementation** | Docker, Compose, multi-stage Dockerfile, Nginx, PostgreSQL, Redis, Prometheus, Grafana |
| **Scalability & Reliability** | `deploy.replicas`, `make scale N=…`, Nginx load balancing + `proxy_next_upstream` failover, healthchecks, `depends_on: service_healthy`, `restart: unless-stopped`, Redis caching, DB connection pool + retry, resource limits |
| **Automation & Deployment** | One-command `make up`, `.env` config, `init.sql` auto-seeding, GitHub Actions CI (tests → image build → compose validation) |
| **Network, Security & Storage** | `data` network is `internal: true`; only Nginx is published; non-root user; read-only filesystem; `cap_drop: ALL`; `no-new-privileges`; secrets in `.env` (git-ignored); `/metrics` blocked publicly; rate limiting; named volumes for Postgres/Redis/Prometheus/Grafana |
| **Code Quality & Documentation** | Pytest unit tests, typed validation, docstrings, comments, this README, Makefile |
| **Innovation & Problem Solving** | Prometheus DNS service discovery that auto-detects new replicas; cache invalidation strategy; instance hostname in responses to prove load balancing |

## Testing failure recovery (good for a demo)
```bash
docker compose kill api            # nginx fails over; Docker restarts containers
docker compose stop redis          # /health returns 503, recovers on start
docker compose restart db          # data persists thanks to the volume
```

## Cleanup
`make down` (keep data) or `make clean` (delete volumes).
