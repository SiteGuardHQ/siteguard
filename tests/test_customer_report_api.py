import unittest
from unittest.mock import patch
from fastapi import FastAPI
from fastapi.testclient import TestClient
from customer_api import router

class CustomerReportAPITests(unittest.TestCase):
    def setUp(self):
        app = FastAPI()
        app.include_router(router)
        self.client = TestClient(app)
        self.url = "/api/customer/sites/example/report"
        env = patch.dict("os.environ", {"SITEGUARD_CUSTOMER_API": "1", "SITEGUARD_CUSTOMER_AUDITS": "1", "SITEGUARD_PRIVATE_PILOT": "1"})
        env.start()
        self.addCleanup(env.stop)

    def test_disabled(self):
        with patch.dict("os.environ", {"SITEGUARD_PRIVATE_PILOT": "0"}):
            with patch("customer_audits.read_audits") as read:
                self.assertEqual(self.client.get(self.url).status_code, 404)
                read.assert_not_called()

    def test_unauthorized(self):
        with patch("customer_audits.read_audits", side_effect=PermissionError):
            self.assertEqual(self.client.get(self.url).status_code, 401)

    def test_missing_report(self):
        with patch("customer_audits.read_audits", return_value=[]):
            self.assertEqual(self.client.get(self.url).status_code, 404)

    def test_unavailable_report(self):
        with patch("customer_audits.read_audits", return_value=[{"checked_at": "2026-01-01T00:00:00+00:00", "state": "unavailable"}]) as read:
            response = self.client.get(self.url)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.headers["cache-control"], "no-store")
            self.assertIsNone(response.json()["report"]["assessment"])
            self.assertEqual(response.json()["report"]["recommendations"], [])
            self.assertEqual(read.call_args.kwargs["limit"], 1)
            self.assertEqual(read.call_args.args[2], "example")

    def test_download_unavailable_assessment(self):
        with patch("customer_audits.read_audits", return_value=[{"checked_at": "2026-01-01T00:00:00+00:00", "state": "unavailable"}]):
            response = self.client.get(self.url + "/download")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.headers["cache-control"], "no-store")
            self.assertEqual(response.headers["content-disposition"], 'attachment; filename="siteguard-report.txt"')
            self.assertTrue(response.headers["content-type"].startswith("text/plain"))
            self.assertIn("no conclusions", response.text)

    def test_download_unauthorized(self):
        with patch("customer_audits.read_audits", side_effect=PermissionError):
            self.assertEqual(self.client.get(self.url + "/download").status_code, 401)

    def test_download_disabled(self):
        with patch.dict("os.environ", {"SITEGUARD_CUSTOMER_AUDITS": "0"}):
            with patch("customer_audits.read_audits") as read:
                self.assertEqual(self.client.get(self.url + "/download").status_code, 404)
                read.assert_not_called()
