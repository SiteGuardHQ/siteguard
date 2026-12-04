import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from api import app

class CustomerAPITests(unittest.TestCase):
    def test_lifecycle(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {
            "SITEGUARD_CUSTOMER_API": "1",
            "SITEGUARD_REGISTRATION": "0",
            "SITEGUARD_CUSTOMER_ORIGIN": "https://siteguard.test",
            "SITEGUARD_ACCOUNTS_DB": str(Path(folder) / "accounts.db"),
        }):
            with TestClient(app, base_url="https://siteguard.test") as client:
                origin = {"Origin": "https://siteguard.test"}
                data = {"email": "test@example.com", "password": "long test password"}
                self.assertEqual(client.post("/api/customer/register", json=data, headers=origin).status_code, 403)
                with patch.dict(os.environ, {"SITEGUARD_REGISTRATION": "1"}):
                    self.assertEqual(client.post("/api/customer/register", json=data).status_code, 403)
                    self.assertEqual(client.post("/api/customer/register", json=data, headers=origin).status_code, 200)
                self.assertEqual(client.get("/api/customer/history").status_code, 401)
                response = client.post("/api/customer/login", json=data, headers=origin)
                self.assertEqual(response.status_code, 200)
                cookie = response.headers["set-cookie"].lower()
                for flag in ("secure", "httponly", "samesite=strict"):
                    self.assertIn(flag, cookie)
                self.assertEqual(client.get("/api/customer/history").json(), {"snapshots": []})
                self.assertEqual(client.post("/api/customer/logout", headers=origin).status_code, 200)
                self.assertEqual(client.get("/api/customer/history").status_code, 401)
                with patch.dict(os.environ, {"SITEGUARD_CUSTOMER_API": "0"}):
                    self.assertEqual(client.get("/api/customer/history").status_code, 404)

    def test_validation_does_not_echo_password(self):
        with patch.dict(os.environ, {"SITEGUARD_CUSTOMER_API": "1", "SITEGUARD_CUSTOMER_ORIGIN": "https://siteguard.test"}):
            with TestClient(app, base_url="https://siteguard.test") as client:
                for endpoint in ("login", "register"):
                    response = client.post("/api/customer/" + endpoint, json={"email": "test@example.com", "password": "secret123"}, headers={"Origin": "https://siteguard.test"})
                    self.assertEqual(response.status_code, 422)
                    self.assertEqual(response.json(), {"detail": "Invalid request"})
                    self.assertNotIn("secret123", response.text)
                    self.assertEqual(response.headers["cache-control"], "no-store")
