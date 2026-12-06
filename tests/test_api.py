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

    def test_public_live_is_opt_in_and_sanitized(self):
        with tempfile.TemporaryDirectory() as folder:
            path = str(Path(folder) / "test.db")
            with patch.dict(os.environ, {"SITEGUARD_DB": path, "SITEGUARD_PUBLIC_LIVE": "0"}):
                client = TestClient(app)
                self.assertEqual(client.get("/api/public/live").status_code, 404)
                with patch.dict(os.environ, {"SITEGUARD_PUBLIC_LIVE": "1"}):
                    self.assertEqual(client.get("/api/public/live").status_code, 503)
                    save_snapshot(path, {"checked_at": "2026-12-06T23:02:58+00:00", "results": [
                        {"url": "https://private.example", "error": "private secret"},
                        {"url": "https://example.com", "healthy": True, "status": 200, "response_ms": 124, "error": "internal secret", "certificate": {"status": "valid", "expires_at": "2027-02-22T23:53:08+00:00", "days_remaining": 78, "error": "certificate secret"}},
                    ]})
                    response = client.get("/api/public/live", headers={"Origin": "https://siteguardhq.github.io"})
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(response.headers["access-control-allow-origin"], "https://siteguardhq.github.io")
                    self.assertEqual(response.headers["cache-control"], "no-store")
                    self.assertEqual(response.json(), {"checked_at": "2026-12-06T23:02:58+00:00", "url": "https://example.com", "healthy": True, "status": 200, "response_ms": 124, "certificate": {"status": "valid", "expires_at": "2027-02-22T23:53:08+00:00", "days_remaining": 78}})
                    self.assertNotIn("secret", response.text)
                    self.assertNotIn("private.example", response.text)
                    save_snapshot(path, {"checked_at": "2026-12-06T23:17:58+00:00", "results": [{"url": "https://private.example"}]})
                    self.assertEqual(client.get("/api/public/live").status_code, 503)
