import random
from locust import HttpUser, task, between

QUESTIONS = [
    "What risks are covered under the motor insurance policy?",
    "What are the major exclusions under the home insurance policy?",
    "Does international travel insurance cover medical emergencies?",
    "What documents are required to submit a motor insurance claim?",
    "Does motor insurance cover damage caused by flooding?",
    "What is the difference between domestic and international travel insurance coverage?",
    "Under what circumstances can an insurance claim be rejected?",
    "Does home insurance cover theft? What conditions apply?",
    "Does travel insurance cover damage to a spacecraft?",
    "What is the price of Bitcoin today?",
]


class RagUser(HttpUser):
    wait_time = between(1, 3)

    @task
    def ask(self):
        self.client.post("/query", json={"question": random.choice(QUESTIONS), "top_k": 10},
                         name="/query", timeout=120)

