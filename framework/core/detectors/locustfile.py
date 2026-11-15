from locust import HttpUser, task, between

class QuickstartUser(HttpUser):
    wait_time = between(1, 2) # انتظار بين 1 و 2 ثانية بين كل مهمة

    @task
    def hello_world(self):
        self.client.get("/hello")
        self.client.get("/world")

    @task(3) # الوزن النسبي 3 يعني أن هذه المهمة ستُنفذ 3 أضعاف المهمة السابقة
    def view_item(self):
        for item_id in range(10):
            self.client.get(f"/item?id={item_id}", name="/item")