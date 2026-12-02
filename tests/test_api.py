import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from api import app
from database import save_snapshot

class ApiTests(unittest.TestCase):
    def test_summary_and_history(self):
        with tempfile.TemporaryDirectory() as folder:
            path = str(Path(folder) / "test.db")
            with patch.dict(os.environ, {"SITEGUARD_DB": path, "SITEGUARD_API_TOKEN": "t"*64}):
                client = TestClient(app)
                self.assertEqual(client.get('/api/v1/latest').status_code, 401)
                self.assertEqual(client.get('/api/v1/latest', headers={'Authorization':'Bearer wrong'}).status_code, 401)
                client.headers['Authorization'] = 'Bearer ' + 't'*64
                self.assertEqual(client.get("/health").json(), {"status": "ok"})
                self.assertIsNone(client.get("/api/v1/latest").json()["snapshot"])
                report = {"checked_at": "2026-01-01", "results": [{"healthy": True}, {"healthy": False}]}
                save_snapshot(path, report)
                self.assertEqual(client.get("/api/v1/summary").json()["healthy"], 1)
                self.assertEqual(client.get("/api/v1/history").json()["snapshots"], [report])
                self.assertEqual(client.get("/api/v1/history?limit=0").status_code, 422)
