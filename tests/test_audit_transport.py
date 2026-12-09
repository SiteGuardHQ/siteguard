import io
import unittest
from email.message import Message
from unittest.mock import patch
from audit_transport import assess_response, collect_approved, MAX_BYTES

class Response:
    def __init__(self, body=b"<head><title>Example</title></head>", status=200, **headers):
        self.status = status
        self.headers = Message()
        self.headers["Content-Type"] = "text/html; charset=utf-8"
        for key, value in headers.items():
            self.headers[key.replace("_", "-")] = value
        self.body = io.BytesIO(body)
    def read(self, size):
        return self.body.read(size)

class AuditTransportTests(unittest.TestCase):
    def test_html(self):
        result = assess_response(Response())
        self.assertEqual(result["state"], "assessed")
        self.assertTrue(result["assessment"]["checks"]["page_title"])

    def test_redirect(self):
        self.assertEqual(assess_response(Response(status=302)), {"state": "unavailable"})

    def test_oversize(self):
        self.assertEqual(assess_response(Response(body=b"x"*(MAX_BYTES+1))), {"state": "unavailable"})

    def test_truncated(self):
        self.assertEqual(assess_response(Response(Content_Length="1000")), {"state": "unavailable"})

    def test_compressed(self):
        self.assertEqual(assess_response(Response(Content_Encoding="gzip")), {"state": "unavailable"})

    def test_wrong_target(self):
        with patch("audit_transport.subprocess.run") as run:
            with self.assertRaises(ValueError):
                collect_approved("https://example.com/a", "https://example.com/b")
            run.assert_not_called()

    def test_invalid_encoding(self):
        self.assertEqual(assess_response(Response(body=b"\xff")), {"state": "unavailable"})
