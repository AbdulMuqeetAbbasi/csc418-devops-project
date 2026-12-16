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
    assert resp.get_json()["service"] == "catalog-service"


def test_metrics_endpoint(client):
    resp = client.get("/metrics")
    assert resp.status_code == 200
    assert b"catalog_http_requests_total" in resp.data


@patch("app.get_db_connection")
def test_list_products(mock_conn, client):
    mock_cursor = MagicMock()
    mock_cursor.fetchall.return_value = [
        {"id": 1, "name": "Cloud Compute Node", "price": 120.0, "stock": 100}
    ]
    mock_conn.return_value.cursor.return_value.__enter__.return_value = mock_cursor

    resp = client.get("/products")
    assert resp.status_code == 200
    data = resp.get_json()
    assert len(data) == 1
    assert data[0]["name"] == "Cloud Compute Node"


@patch("app.get_db_connection")
def test_reserve_stock_success(mock_conn, client):
    mock_cursor = MagicMock()
    mock_cursor.fetchone.return_value = {
        "id": 1,
        "name": "Cloud Compute Node",
        "price": 120.0,
        "stock": 98,
    }
    mock_conn.return_value.cursor.return_value.__enter__.return_value = mock_cursor

    resp = client.post("/products/1/reserve", json={"quantity": 2})
    assert resp.status_code == 200
    assert resp.get_json()["stock"] == 98


def test_reserve_stock_invalid_quantity(client):
    resp = client.post("/products/1/reserve", json={"quantity": 0})
    assert resp.status_code == 400
