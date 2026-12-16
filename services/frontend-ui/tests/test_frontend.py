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
    assert resp.get_json()["service"] == "frontend-ui"


@patch("app.requests.get")
def test_index_renders_products_and_orders(mock_get, client):
    products_resp = MagicMock(status_code=200)
    products_resp.json.return_value = [
        {"id": 1, "name": "Cloud Compute Node", "price": 120.0, "stock": 100}
    ]
    orders_resp = MagicMock(status_code=200)
    orders_resp.json.return_value = []
    mock_get.side_effect = [products_resp, orders_resp]

    resp = client.get("/")
    assert resp.status_code == 200
    assert b"CloudMart Microservices Store" in resp.data
    assert b"Cloud Compute Node" in resp.data


@patch("app.requests.post")
def test_place_order_redirects_with_confirmation(mock_post, client):
    mock_post.return_value.status_code = 201
    mock_post.return_value.json.return_value = {
        "id": 1,
        "quantity": 2,
        "product_name": "Cloud Compute Node",
    }

    resp = client.post("/place-order", data={"product_id": "1", "quantity": "2"})
    assert resp.status_code == 302
    assert "Order+%231+confirmed" in resp.headers["Location"]
