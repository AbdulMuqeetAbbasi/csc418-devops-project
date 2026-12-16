import os
import time
import requests
import psycopg2
from psycopg2.extras import RealDictCursor
from flask import Flask, jsonify, request, g, Response
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST

app = Flask(__name__)

CATALOG_SERVICE_URL = os.getenv("CATALOG_SERVICE_URL", "http://catalog-service:5001")

REQUEST_COUNT = Counter(
    "order_http_requests_total",
    "Total HTTP requests to order-service",
    ["method", "endpoint", "status"],
)
REQUEST_LATENCY = Histogram(
    "order_http_request_duration_seconds",
    "HTTP request latency in seconds for order-service",
    ["endpoint"],
)


def get_db_connection():
    """Create a PostgreSQL connection using environment variables."""
    return psycopg2.connect(
        host=os.getenv("DB_HOST", "postgres-service"),
        port=int(os.getenv("DB_PORT", "5432")),
        dbname=os.getenv("DB_NAME", "shopdb"),
        user=os.getenv("DB_USER", "postgres"),
        password=os.getenv("DB_PASSWORD", "postgres"),
        cursor_factory=RealDictCursor,
    )


@app.before_request
def start_timer():
    g.start_time = time.time()


@app.after_request
def record_metrics(response):
    if request.path != "/metrics":
        elapsed = time.time() - getattr(g, "start_time", time.time())
        REQUEST_COUNT.labels(request.method, request.path, response.status_code).inc()
        REQUEST_LATENCY.labels(request.path).observe(elapsed)
    return response


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "healthy", "service": "order-service"}), 200


@app.route("/metrics", methods=["GET"])
def metrics():
    return Response(generate_latest(), mimetype=CONTENT_TYPE_LATEST)


@app.route("/orders", methods=["GET"])
def list_orders():
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, product_id, product_name, quantity, total_price::float, status, created_at
                FROM orders
                ORDER BY id DESC
                LIMIT 50;
                """
            )
            rows = cur.fetchall()
        for r in rows:
            if r.get("created_at"):
                r["created_at"] = r["created_at"].isoformat()
        return jsonify(rows), 200
    finally:
        conn.close()


@app.route("/orders", methods=["POST"])
def create_order():
    data = request.get_json(silent=True) or {}
    product_id = data.get("product_id")
    quantity = data.get("quantity")

    if not isinstance(product_id, int) or not isinstance(quantity, int) or quantity <= 0:
        return jsonify({"error": "Invalid product_id or quantity"}), 400

    # Reserve stock from catalog-service (inter-service communication)
    try:
        reserve_resp = requests.post(
            f"{CATALOG_SERVICE_URL}/products/{product_id}/reserve",
            json={"quantity": quantity},
            timeout=5,
        )
    except requests.RequestException as exc:
        return jsonify({"error": f"Catalog service unavailable: {exc}"}), 503

    if reserve_resp.status_code != 200:
        return jsonify(reserve_resp.json()), reserve_resp.status_code

    product = reserve_resp.json()
    total_price = round(float(product["price"]) * quantity, 2)

    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO orders (product_id, product_name, quantity, total_price, status)
                VALUES (%s, %s, %s, %s, 'CONFIRMED')
                RETURNING id, product_id, product_name, quantity, total_price::float, status, created_at;
                """,
                (product_id, product["name"], quantity, total_price),
            )
            order = cur.fetchone()
            conn.commit()
        if order.get("created_at"):
            order["created_at"] = order["created_at"].isoformat()
        return jsonify(order), 201
    finally:
        conn.close()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5002")))
