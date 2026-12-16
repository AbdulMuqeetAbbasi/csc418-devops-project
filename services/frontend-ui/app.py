import os
import socket
import time
import requests
from flask import Flask, render_template, request, redirect, url_for, jsonify, g, Response
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST

app = Flask(__name__)

CATALOG_SERVICE_URL = os.getenv("CATALOG_SERVICE_URL", "http://catalog-service:5001")
ORDER_SERVICE_URL = os.getenv("ORDER_SERVICE_URL", "http://order-service:5002")
APP_VERSION = os.getenv("APP_VERSION", "v1.0")

REQUEST_COUNT = Counter(
    "frontend_http_requests_total",
    "Total HTTP requests to frontend-ui",
    ["method", "endpoint", "status"],
)
REQUEST_LATENCY = Histogram(
    "frontend_http_request_duration_seconds",
    "HTTP request latency in seconds for frontend-ui",
    ["endpoint"],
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
    return jsonify({"status": "healthy", "service": "frontend-ui", "version": APP_VERSION}), 200


@app.route("/metrics", methods=["GET"])
def metrics():
    return Response(generate_latest(), mimetype=CONTENT_TYPE_LATEST)


@app.route("/", methods=["GET"])
def index():
    error = request.args.get("error")
    message = request.args.get("message")
    products = []
    orders = []
    try:
        p_resp = requests.get(f"{CATALOG_SERVICE_URL}/products", timeout=5)
        if p_resp.status_code == 200:
            products = p_resp.json()
    except requests.RequestException as exc:
        error = f"Catalog service error: {exc}"

    try:
        o_resp = requests.get(f"{ORDER_SERVICE_URL}/orders", timeout=5)
        if o_resp.status_code == 200:
            orders = o_resp.json()
    except requests.RequestException as exc:
        error = f"{error + ' | ' if error else ''}Order service error: {exc}"

    return render_template(
        "index.html",
        products=products,
        orders=orders,
        app_version=APP_VERSION,
        hostname=socket.gethostname(),
        error=error,
        message=message,
    )


@app.route("/place-order", methods=["POST"])
def place_order():
    product_id = request.form.get("product_id", type=int)
    quantity = request.form.get("quantity", type=int)
    if not product_id or not quantity or quantity <= 0:
        return redirect(url_for("index", error="Please select a valid product and positive quantity."))

    try:
        resp = requests.post(
            f"{ORDER_SERVICE_URL}/orders",
            json={"product_id": product_id, "quantity": quantity},
            timeout=5,
        )
        if resp.status_code == 201:
            order = resp.json()
            return redirect(
                url_for(
                    "index",
                    message=f"Order #{order['id']} confirmed for {order['quantity']}x {order['product_name']}!",
                )
            )
        err_msg = resp.json().get("error", "Order failed")
        return redirect(url_for("index", error=err_msg))
    except requests.RequestException as exc:
        return redirect(url_for("index", error=f"Order service unavailable: {exc}"))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")))
