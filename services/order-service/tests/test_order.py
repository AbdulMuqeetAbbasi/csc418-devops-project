from datetime import datetime
from unittest.mock import MagicMock, patch
import pytest
from app import app


@pytest.fixture
def client():
    app.config["TESTING"] = True
    with app.test_client() as client:
        yield client


def test_health(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.get_json()["service"] == "order-service"


@patch("app.get_db_connection")
def test_list_orders(mock_conn, client):
    mock_cursor = MagicMock()
    mock_cursor.fetchall.return_value = [
        {
            "id": 1,
            "product_id": 1,
            "product_name": "Cloud Compute Node",
            "quantity": 2,
            "total_price": 240.0,
            "status": "CONFIRMED",
            "created_at": datetime(2026, 12, 16, 12, 0, 0),
        }
    ]
    mock_conn.return_value.cursor.return_value.__enter__.return_value = mock_cursor

    resp = client.get("/orders")
    assert resp.status_code == 200
    assert resp.get_json()[0]["status"] == "CONFIRMED"


@patch("app.get_db_connection")
@patch("app.requests.post")
def test_create_order_success(mock_post, mock_conn, client):
    mock_post.return_value.status_code = 200
    mock_post.return_value.json.return_value = {
        "id": 1,
        "name": "Cloud Compute Node",
        "price": 120.0,
        "stock": 98,
    }
    mock_cursor = MagicMock()
    mock_cursor.fetchone.return_value = {
        "id": 10,
        "product_id": 1,
        "product_name": "Cloud Compute Node",
        "quantity": 2,
        "total_price": 240.0,
        "status": "CONFIRMED",
        "created_at": datetime(2026, 12, 16, 12, 0, 0),
    }
    mock_conn.return_value.cursor.return_value.__enter__.return_value = mock_cursor

    resp = client.post("/orders", json={"product_id": 1, "quantity": 2})
    assert resp.status_code == 201
    assert resp.get_json()["total_price"] == 240.0


def test_create_order_invalid_payload(client):
    resp = client.post("/orders", json={"product_id": "bad", "quantity": -1})
    assert resp.status_code == 400
