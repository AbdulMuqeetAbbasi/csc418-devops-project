import os
import time
import psycopg2
from psycopg2.extras import RealDictCursor
from flask import Flask, jsonify, request, g, Response
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST

app = Flask(__name__)

REQUEST_COUNT = Counter(
    "catalog_http_requests_total",
    "Total HTTP requests to catalog-service",
    ["method", "endpoint", "status"],
)
REQUEST_LATENCY = Histogram(
    "catalog_http_request_duration_seconds",
    "HTTP request latency in seconds for catalog-service",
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
    return jsonify({"status": "healthy", "service": "catalog-service"}), 200


@app.route("/metrics", methods=["GET"])
def metrics():
    return Response(generate_latest(), mimetype=CONTENT_TYPE_LATEST)


@app.route("/products", methods=["GET"])
def list_products():
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id, name, price::float, stock FROM products ORDER BY id;")
            rows = cur.fetchall()
        return jsonify(rows), 200
    finally:
        conn.close()


@app.route("/products/<int:product_id>", methods=["GET"])
def get_product(product_id):
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, name, price::float, stock FROM products WHERE id = %s;",
                (product_id,),
            )
            row = cur.fetchone()
        if not row:
            return jsonify({"error": "Product not found"}), 404
        return jsonify(row), 200
    finally:
        conn.close()


@app.route("/products/<int:product_id>/reserve", methods=["POST"])
def reserve_stock(product_id):
    data = request.get_json(silent=True) or {}
    quantity = data.get("quantity", 0)
    if not isinstance(quantity, int) or quantity <= 0:
        return jsonify({"error": "Quantity must be a positive integer"}), 400

    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE products
                SET stock = stock - %s
                WHERE id = %s AND stock >= %s
                RETURNING id, name, price::float, stock;
                """,
                (quantity, product_id, quantity),
            )
            updated = cur.fetchone()
            conn.commit()
        if not updated:
            return jsonify({"error": "Insufficient stock or product not found"}), 400
        return jsonify(updated), 200
    finally:
        conn.close()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5001")))
