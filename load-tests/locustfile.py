import random
from locust import HttpUser, task, between


class CloudMartUser(HttpUser):
    wait_time = between(0.2, 0.8)

    @task(4)
    def browse_catalog(self):
        self.client.get("/")

    @task(2)
    def check_health(self):
        self.client.get("/health")

    @task(1)
    def place_order(self):
        product_id = random.randint(1, 5)
        self.client.post(
            "/place-order",
            data={"product_id": str(product_id), "quantity": "1"},
            allow_redirects=True,
        )
