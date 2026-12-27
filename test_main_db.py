from fastapi.testclient import TestClient
from main_db import app

client = TestClient(app)

def test_health():
    assert client.get("/health").status_code == 200

def test_create_and_get_order():
    created = client.post("/orders", json={"item": "pizza", "quantity": 2})
    assert created.status_code == 201
    order_id = created.json()["id"]
    assert client.get(f"/orders/{order_id}").json()["item"] == "burger"
