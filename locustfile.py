from locust import HttpUser, between, task


class SensorApiUser(HttpUser):
    wait_time = between(0.5, 2)

    @task(3)
    def list_measurements(self):
        self.client.get("/measurements?limit=100&offset=0", name="/measurements")

    @task(1)
    def list_sensors(self):
        self.client.get("/sensors?limit=20&offset=0", name="/sensors")

    @task(1)
    def get_summary(self):
        self.client.get("/measurements/summary", name="/measurements/summary")
