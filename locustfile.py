"""Load test: `locust -f locustfile.py --host http://localhost:8000`

Each simulated user registers, logs in, then creates, reads, lists and deletes instances.
"""
import random
import uuid

from locust import HttpUser, between, task


class ApiUser(HttpUser):
    wait_time = between(0.5, 2)

    def on_start(self):
        email = f"load-{uuid.uuid4().hex[:10]}@example.com"
        password = "password123"
        self.client.post("/auth/register", json={"email": email, "password": password})
        r = self.client.post("/auth/login", data={"username": email, "password": password})
        self.headers = {"Authorization": f"Bearer {r.json()['access_token']}"}
        self.ids = []

    @task(3)
    def list_instances(self):
        self.client.get("/instances?page_size=20", headers=self.headers, name="/instances [list]")

    @task(2)
    def create_instance(self):
        r = self.client.post(
            "/instances",
            json={
                "label": f"srv-{uuid.uuid4().hex[:8]}",
                "region": random.choice(["us-east", "eu-west", "ap-south"]),
                "plan": "nano-1gb",
            },
            headers=self.headers,
            name="/instances [create]",
        )
        if r.status_code == 201:
            self.ids.append(r.json()["id"])

    @task(2)
    def get_instance(self):
        if self.ids:
            self.client.get(f"/instances/{random.choice(self.ids)}", headers=self.headers, name="/instances/{id}")

    @task(1)
    def delete_instance(self):
        if self.ids:
            iid = self.ids.pop()
            self.client.delete(f"/instances/{iid}", headers=self.headers, name="/instances/{id} [delete]")
