"""Task API: Flask + PostgreSQL + Redis cache + Prometheus metrics."""
import json
import os
import socket
import time

import psycopg2
import psycopg2.pool
import redis
from flask import Flask, jsonify, request
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

app = Flask(__name__)

REQUESTS = Counter("api_requests_total", "Total requests", ["method", "endpoint", "status"])
LATENCY = Histogram("api_request_seconds", "Request latency", ["endpoint"])
CACHE_HITS = Counter("api_cache_hits_total", "Redis cache hits")
CACHE_MISSES = Counter("api_cache_misses_total", "Redis cache misses")

cache = redis.Redis(host=os.getenv("REDIS_HOST", "redis"), port=6379, decode_responses=True)
_pool = None


def get_pool():
    """Lazy connection pool with retry so the app survives a slow DB start."""
    global _pool
    if _pool is None:
        for _ in range(10):
            try:
                _pool = psycopg2.pool.SimpleConnectionPool(
                    1, 5,
                    host=os.getenv("DB_HOST", "db"),
                    dbname=os.getenv("POSTGRES_DB"),
                    user=os.getenv("POSTGRES_USER"),
                    password=os.getenv("POSTGRES_PASSWORD"),
                )
                break
            except psycopg2.OperationalError:
                time.sleep(2)
        else:
            raise RuntimeError("database unavailable")
    return _pool


@app.before_request
def start_timer():
    request._start = time.time()


@app.after_request
def record(resp):
    endpoint = request.path
    REQUESTS.labels(request.method, endpoint, resp.status_code).inc()
    LATENCY.labels(endpoint).observe(time.time() - getattr(request, "_start", time.time()))
    return resp


@app.get("/health")
def health():
    """Liveness/readiness probe: checks DB and Redis."""
    try:
        pool = get_pool()
        conn = pool.getconn()
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
        finally:
            pool.putconn(conn)
        cache.ping()
        return jsonify(status="ok", instance=socket.gethostname())
    except Exception as exc:  # noqa: BLE001
        return jsonify(status="unhealthy", error=str(exc)), 503


@app.get("/tasks")
def list_tasks():
    cached = cache.get("tasks")
    if cached:
        CACHE_HITS.inc()
        return jsonify(source="cache", instance=socket.gethostname(), tasks=json.loads(cached))
    CACHE_MISSES.inc()
    pool = get_pool()
    conn = pool.getconn()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id, title, done FROM tasks ORDER BY id")
            tasks = [{"id": r[0], "title": r[1], "done": r[2]} for r in cur.fetchall()]
    finally:
        pool.putconn(conn)
    cache.setex("tasks", 30, json.dumps(tasks))
    return jsonify(source="database", instance=socket.gethostname(), tasks=tasks)


@app.post("/tasks")
def create_task():
    data = request.get_json(silent=True) or {}
    title = str(data.get("title", "")).strip()
    if not title or len(title) > 200:
        return jsonify(error="title is required (max 200 chars)"), 400
    pool = get_pool()
    conn = pool.getconn()
    try:
        with conn.cursor() as cur:
            cur.execute("INSERT INTO tasks (title) VALUES (%s) RETURNING id", (title,))
            task_id = cur.fetchone()[0]
        conn.commit()
    finally:
        pool.putconn(conn)
    cache.delete("tasks")  # invalidate cache
    return jsonify(id=task_id, title=title, done=False), 201


@app.get("/metrics")
def metrics():
    return generate_latest(), 200, {"Content-Type": CONTENT_TYPE_LATEST}
